"""PalGeo AI | Abd Alkareem Shafie, Bushra Hourani, Sofyan Alawneh."""
import asyncio
import json

import folium
from folium.plugins import Draw
import pandas as pd
import plotly.express as px
import streamlit as st
from streamlit_folium import st_folium
from shapely.geometry import shape
from presentation import FIELDS, LAYERS, WARNINGS, heading, presentation, tables

import agent
import pcbs
from gis import DATA, PILOT, feature, layer

st.set_page_config(page_title="PalGeo AI",page_icon="🌿",layout="wide")
ss = st.session_state
for key,value in {"chat":[],"result":None,"context":None,"point":None,"boundary":None,
                  "last_draw":None,"last_click":None,"map_revision":0}.items():
    ss.setdefault(key,value)

# Apply model-driven changes before Streamlit binds the widget on this run.
if "pending_threshold" in ss:
    ss["distance_threshold"] = ss.pop("pending_threshold")
ss.setdefault("distance_threshold",500)

with st.sidebar:
    language = st.radio("Language / اللغة",["English","العربية"],horizontal=True)
    ar = language == "العربية"
    def tr(en,arabic):
        return arabic if ar else en
    st.header(tr("Study controls","أدوات الدراسة"))
    st.selectbox(tr("Pilot area","منطقة الدراسة"),[tr("Ramallah · pilot window","رام الله · نطاق الدراسة")])
    distance = st.slider(tr("Straight-line threshold (m)","مسافة الخط المستقيم (م)"),1,5000,key="distance_threshold")
    tiles = st.toggle(tr("Online base map","خريطة أساس عبر الإنترنت"),value=True)
    visible = st.multiselect(tr("Map layers","طبقات الخريطة"),
        list(LAYERS),default=["Schools","Health","Parks"],key="visible_layers",
        format_func=lambda key: LAYERS[key] if ar else key)
    if st.button(tr("Clear map selection","مسح تحديد الخريطة")):
        ss.update(point=None,boundary=None,map_revision=ss.map_revision+1)
        st.rerun()
    with st.expander(tr("Data and service status","حالة البيانات والخدمات")):
        for name,label in [("landuse","GeoMOLG"),("facilities","OSM facilities"),("roads","OSM roads"),
                           ("buildings","OSM buildings"),("localities","PCBS boundaries")]:
            _,source = layer(name)
            st.write(f"{label} · "+(str(source.get("date") or tr("available","متاح"))
                     if source else tr("snapshot unavailable","البيانات غير متاحة")))
        st.write("PCBS · "+f'{len(pcbs.records())} '+tr("published records","سجل منشور"))
        st.write("RAG · "+tr("Index available","الفهرس متاح") if (DATA/"planning_index.json").exists()
                 else "RAG · "+tr("Verified planning index unavailable","الفهرس التخطيطي غير متاح"))
        if st.button(tr("Check MCP and LLM","فحص MCP والنموذج")):
            try:
                asyncio.run(agent.direct("list_layers",{}))
                st.success("MCP · stdio OK")
            except Exception:
                st.error("MCP · "+tr("check failed","فشل الفحص"))
            st.write(f"{agent.MODEL} · "+(tr("available","متاح") if agent.health() else tr("unavailable","غير متاح")))
    with st.expander(tr("About the project","حول المشروع")):
        st.write(tr("An-Najah National University · Spatial Data Analysis","جامعة النجاح الوطنية · تحليل البيانات المكانية"))
        st.write("Abd Alkareem Shafie — Team Leader")
        st.write("Bushra Hourani — Team Member")
        st.write("Sofyan Alawneh — Team Member")

st.markdown("""
<style>
.stApp {background:#f6f2e9;color:#191F1C}
[data-testid=stSidebar] {background:#E8D3A8}
.pal-head {background:#273B31;color:#E8D3A8;border-radius:20px;padding:25px 30px;margin-bottom:14px;border-bottom:5px solid #BC7957}
.pal-head h1 {color:#fff5e2;padding:0;font-size:2.65rem;margin:0}
.pal-head p {margin:4px 0 0;font-size:1.02rem}
.stButton button {border-radius:12px;border-color:#768369}
[data-testid=stChatMessage] {background:#fffaf0;color:#191F1C;border-radius:14px}
[data-testid=stChatMessage] p {unicode-bidi:plaintext;text-align:start}
[data-testid=stAppViewContainer], [data-testid=stSidebar] {font-family: "Segoe UI", Tahoma, Arial, sans-serif}
.stButton button, .stDownloadButton button {color:#191F1C;background:#fff7e5;border-color:#768369}
</style>
""",unsafe_allow_html=True)
if ar:
    st.markdown("""<style>[data-testid=stChatInput] textarea,
    [data-testid=stSidebar] [data-testid=stMarkdownContainer] {direction:rtl;text-align:right}</style>""",
    unsafe_allow_html=True)
st.markdown(f'<div class="pal-head" dir="{ "rtl" if ar else "ltr" }"><h1>◈ PalGeo AI</h1>'
            f'<p>{tr("Intelligent Spatial Analysis & Urban Planning Assistant","المساعد الذكي للتحليل المكاني والتخطيط الحضري في فلسطين")}</p></div>',
            unsafe_allow_html=True)

palette = {"school":"#713F4A","hospital":"#BC7957","clinic":"#BC7957","pharmacy":"#BC7957",
           "park":"#768369","playground":"#768369","green_space":"#768369","commercial":"#BC7957",
           "residential":"#E8D3A8","outside_buffer":"#713F4A","buffer":"#768369",
           "result":"#713F4A","walking_route":"#713F4A","building":"#273B31","boundary":"#191F1C"}

def draw_features(map_, name, features, fallback):
    if not features:
        return
    def style(item):
        color = palette.get(item["properties"].get("category"),palette.get(fallback,"#273B31"))
        category = item["properties"].get("category")
        opacity = 0.035 if fallback=="boundary" else 0.42 if category=="outside_buffer" else 0.20
        return {"color":color,"fillColor":color,"weight":4 if category=="walking_route" else 2,
                "fillOpacity":opacity}
    folium.GeoJson({"type":"FeatureCollection","features":features},name=name,style_function=style,
        marker=folium.CircleMarker(radius=5,fill=True,fill_opacity=0.85)).add_to(map_)

@st.cache_data(show_spinner=False)
def preview(name, types=(), cap=900):
    items,_ = layer(name)
    return [feature(g,{"category":p.get("category"),"osm_id":p.get("osm_id")})
            for g,p in items if not types or p.get("category") in types][:cap]

map_col, chat_col = st.columns([1.4,1],gap="large")
with map_col:
    st.subheader(tr("Study map","خريطة الدراسة"))
    m = folium.Map(location=[31.905,35.197],zoom_start=13,tiles="OpenStreetMap" if tiles else None)
    draw_features(m,tr("Pilot analysis window","نطاق الدراسة التجريبي"),[{"type":"Feature","geometry":PILOT,"properties":{"category":"boundary"}}],"boundary")
    if ss.boundary:
        draw_features(m,tr("Drawn boundary","الحدود المرسومة"),[{"type":"Feature","geometry":ss.boundary,"properties":{}}],"boundary")
    if ss.point:
        lon,lat = ss.point["coordinates"]
        folium.Marker([lat,lon],tooltip=tr("Selected point","النقطة المحددة")).add_to(m)
    for label,key,types in [("Schools","facilities",("school",)),("Health","facilities",("hospital","clinic","pharmacy")),
            ("Parks","facilities",("park","playground")),("Roads","roads",()),("Buildings","buildings",()),
            ("Planned land use","landuse",())]:
        if label in visible:
            draw_features(m,LAYERS[label] if ar else label,preview(key,types),"layer")
    results = ss.result["features"] if ss.result else []
    if results:
        draw_features(m,tr("Analysis result","نتائج التحليل"),results,"result")
        focus = ss.result.get("focus_bounds")
        boxes = [shape(focus).bounds] if focus else [shape(f["geometry"]).bounds for f in results
                 if f["properties"].get("category")!="buffer"]
        if focus:
            for item in results:
                geometry = shape(item["geometry"])
                if not geometry.is_empty:
                    marker = geometry.representative_point()
                    folium.CircleMarker([marker.y,marker.x],radius=5,color="#713F4A",
                                        fill=True,fill_opacity=0.9).add_to(m)
        if not boxes:
            boxes = [shape(ss.boundary or PILOT).bounds]
        m.fit_bounds([[min(b[1] for b in boxes),min(b[0] for b in boxes)],
                      [max(b[3] for b in boxes),max(b[2] for b in boxes)]],max_zoom=14 if focus else 16, padding=(28,28))
    Draw(export=False,draw_options={"polyline":False,"circle":False,"circlemarker":False,"marker":False},
         edit_options={"edit":False,"remove":False}).add_to(m)
    folium.LayerControl().add_to(m)
    state = st_folium(m,key=f"study-map-{ss.map_revision}",height=520,use_container_width=True,
                      returned_objects=["last_clicked","last_active_drawing"])
    click = state.get("last_clicked")
    drawing = state.get("last_active_drawing")
    if click and click != ss.last_click:
        ss.last_click = click
        ss.point = {"type":"Point","coordinates":[click["lng"],click["lat"]]}
    if drawing and drawing != ss.last_draw:
        ss.last_draw = drawing
        ss.boundary = drawing["geometry"]
        ss.point = None
    st.caption(tr("Click a point or draw a polygon. Burgundy · schools and results. Terracotta · health. Olive · parks and buffers.",
                  "حدد نقطة أو ارسم مضلعًا. عنابي: المدارس والنتائج. طيني: الصحة. زيتوني: الحدائق والنطاقات."))
    if ss.boundary:
        st.caption(tr("Drawn study boundary active","حدود الدراسة المرسومة مفعلة"))
    chosen_road = None
    if ss.point:
        from gis import project
        location = project(ss.point)
        nearby_roads,_ = layer("roads")
        if nearby_roads:
            road, tags = min(nearby_roads, key=lambda item: item[0].distance(location))
            if road.distance(location) <= 30 and st.checkbox(
                tr("Use nearest road to the marked point","استخدم أقرب طريق للنقطة المحددة"),key="road_selected"):
                chosen_road = tags.get("osm_id")
                st.caption(tags.get("name:ar" if ar else "name") or chosen_road)
        st.caption(tr("Map point selected","تم تحديد نقطة على الخريطة"))
    st.caption("© OpenStreetMap contributors · https://www.openstreetmap.org/copyright")

with chat_col:
    st.subheader(tr("Planning assistant","المساعد التخطيطي"))
    for question,response in ss.chat:
        st.chat_message("user").write(question)
        st.chat_message("assistant").write(response)
    suggested = [
        tr(f"Show planned residential areas more than {distance} metres from mapped schools.",
           f"وين المناطق السكنية المخططة اللي بتبعد أكثر من {distance} متر عن المدارس؟"),
        tr("What is Ramallah's projected population in 2026?","ما عدد السكان المتوقع في رام الله سنة 2026؟"),
        tr("Find the nearest clinic or hospital.","وين أقرب عيادة أو مستشفى؟"),
    ]
    picked = st.selectbox(tr("Suggested question","سؤال مقترح"),suggested)
    submitted = st.button(tr("Ask suggested question","اطرح السؤال المقترح"))
    prompt = st.chat_input(tr("Ask about the study area","اسأل عن منطقة الدراسة"))
    if prompt or submitted:
        question = prompt or picked
        try:
            with st.spinner(tr("Analysing…","جارٍ التحليل…")):
                if not agent.health():
                    raise RuntimeError(tr("The selected LLM is unavailable. Check Ollama and the configured model.",
                                          "النموذج غير متاح. تحقق من Ollama والنموذج المحدد."))
                reply,new_result,context = asyncio.run(agent.ask(question,"Arabic" if ar else "English",
                                                      ss.point,ss.boundary,ss.context,chosen_road))
                ss.context = context
                if new_result is not None:
                    ss.result = new_result
                    ss.map_revision += 1
                    threshold = context["args"].get("distance_m") if context else None
                    if new_result["status"]=="ok" and isinstance(threshold,(int,float)):
                        ss["pending_threshold"] = round(threshold)
        except RuntimeError as exc:
            reply = str(exc)
        except Exception:
            reply = tr("The request could not be completed. Check the model, map selection and service status.",
                       "تعذر إكمال الطلب. تحقق من النموذج وتحديد الخريطة وحالة الخدمات.")
        ss.chat.append((question,reply))
        st.rerun()

st.divider()
with st.expander(tr("Direct analysis tools","أدوات التحليل المباشر"),expanded=not ss.result):
    st.caption(tr("Run deterministic MCP tools directly, without a language model.",
                  "تشغيل أدوات MCP مباشرة دون نموذج لغوي."))
    operations = {
        tr("Mapped schools, parks and playgrounds","المدارس والحدائق والملاعب"):("count_facilities",{"types":["school","park","playground"]}),
        tr("Nearest clinic or hospital","أقرب عيادة أو مستشفى"):("find_nearest_facility",{"types":["clinic","hospital"]}),
        tr("Nearby schools","المدارس القريبة"):("find_nearby_facilities",{"types":["school"],"distance_m":distance}),
        tr("Walk to a school","مسار مشي إلى مدرسة"):("walking_route",{"types":["school"]}),
        tr("Planned-road overlap","تقاطع الطرق المخططة"):("planned_road_intersection",{}),
        tr("Buildings near selected road","المباني قرب الطريق المحدد"):("calculate_building_coverage",{"road_osm_id":chosen_road or "unselected","distance_m":100}),
        tr("Housing comparison","مقارنة المساكن"):("compare_housing",{}),
        tr("Planned green space and parks","المساحات الخضراء المخططة والحدائق"):("compare_green_space",{}),
        tr("Road lengths","أطوال الطرق"):("calculate_road_lengths",{}),
        tr("Building coverage","تغطية المباني"):("calculate_building_coverage",{}),
        tr("Planned land use at point","التصنيف عند النقطة"):("query_land_use",{}),
        tr("Land-use areas","مساحات الاستعمالات"):("calculate_land_use_areas",{}),
        tr("Three largest planned green spaces","أكبر ثلاث مساحات خضراء مخططة"):("query_land_use",{"category":["green_space"],"largest":3}),
        tr("Education and mapped schools","التعليم والمدارس على الخريطة"):("education_and_schools",{}),
        tr("Residential school screening","تغطية المدارس للمناطق السكنية"):("find_residential_areas_outside_school_buffers",{"distance_m":distance}),
        tr("Population growth 2020–2026","النمو السكاني 2020–2026"):("compare_population_growth",{}),
        tr("Ramallah projection 2026","تقدير سكان رام الله 2026"):("get_population_projection",{"code":"301810","year":2026}),
    }
    operation = st.selectbox(tr("Operation","العملية"),list(operations))
    if st.button(tr("Run analysis","تشغيل التحليل")):
        tool,params = operations[operation]
        params = dict(params)
        if tool == "walking_route":
            params.update(point=ss.point)
        elif tool == "planned_road_intersection":
            params.update(boundary=ss.boundary)
        elif tool in {"find_nearest_facility","find_nearby_facilities"}:
            params.update(point=ss.point,boundary=ss.boundary)
        elif tool == "query_land_use":
            params.update(point=ss.point if not params else None,boundary=ss.boundary)
        elif tool.startswith("calculate_") or tool in {"count_facilities","find_residential_areas_outside_school_buffers","education_and_schools"}:
            params.update(boundary=ss.boundary)
        try:
            with st.spinner(tr("Running MCP tool…","جارٍ تشغيل أداة MCP…")):
                ss.result = asyncio.run(agent.direct(tool,params))
                ss.map_revision += 1
            st.rerun()
        except Exception:
            st.error(tr("The tool could not process this selection. Draw a site inside the pilot window.",
                        "تعذر تحليل التحديد. ارسم الموقع داخل نطاق الدراسة."))

if ss.result:
    output = ss.result
    st.subheader(tr("Analysis results","نتائج التحليل"))
    for warning in output["warnings"]:
        st.warning(WARNINGS.get(warning,warning) if ar else warning)
    for kind,rows in tables(output["rows"]):
        if kind=="summary":
            first = rows[0]
            a,b,c = st.columns(3)
            a.metric(tr("Distance threshold","عتبة المسافة"),f'{first["threshold_m"]:g} '+tr("m","م"))
            b.metric(tr("Outside buffers","خارج النطاقات"),f'{first["dunams"]:,.2f} '+tr("dunams","دونم"))
            c.metric(tr("Study area share","حصة نطاق الدراسة"),f'{first["percent_of_study_area"]:.2f}%')
        elif kind=="rankings":
            start,end = rows[0]["start_year"],rows[0]["end_year"]
            st.markdown(f'**{tr("Projected population growth ranking","ترتيب النمو السكاني المتوقع")} · {start}–{end}**')
        table = pd.DataFrame(presentation(rows,ar))
        st.dataframe(table,hide_index=True,width="stretch")
        for label,number in [("geography","absolute_growth"),("category","mapped_count"),
                             ("category","length_km"),("designation","area_m2")]:
            x,y = heading(label,ar),heading(number,ar)
            if {x,y} <= set(table.columns):
                chart=px.bar(table,x=x,y=y,text_auto=",.3~f",title=y,color_discrete_sequence=["#713F4A"])
                chart.update_layout(paper_bgcolor="#f6f2e9",plot_bgcolor="#fff7e5",
                                    font=dict(color="#191F1C",family="Segoe UI, Tahoma, Arial"))
                st.plotly_chart(chart,width="stretch")
                break
        export = table.copy()
        export[tr("Sources","المصادر")] = json.dumps(output["sources"],ensure_ascii=False)
        export[tr("Limitations","القيود")] = " | ".join(output["warnings"])
        st.download_button(f'CSV · {tr({"summary":"Summary","rankings":"Ranking","detail":"Results"}[kind],{"summary":"الملخص","rankings":"الترتيب","detail":"النتائج"}[kind])}',
                           export.to_csv(index=False).encode("utf-8-sig"),f"palgeo-{kind}.csv","text/csv",key=f"csv-{kind}")
    if output["features"]:
        collection = {"type":"FeatureCollection","features":output["features"],
                      "sources":output["sources"],"warnings":output["warnings"]}
        st.download_button("GeoJSON",json.dumps(collection,ensure_ascii=False),"palgeo-results.geojson","application/geo+json")
    summary = {"analysis_crs":output["analysis_crs"],"rows":output["rows"],
               "sources":output["sources"],"warnings":output["warnings"]}
    st.download_button(tr("Analysis summary","ملخص التحليل"),json.dumps(summary,ensure_ascii=False,indent=2),
                       "palgeo-summary.json","application/json")
    for source in {s.get("url",""):s for s in output["sources"]}.values():
        st.write(f'{source.get("name","Source")} · {source.get("date","")} · {source.get("url","")}')
    for passage in output.get("passages",[]):
        location = (tr("Article","المادة")+" "+passage["article"]) if passage.get("article") else (
            tr("Page","صفحة")+" "+str(passage.get("page") or ""))
        st.markdown(f'**[{passage["title"]}]({passage["url"]}) ? {location}**')
        st.write(passage.get("text_ar",passage["text"]) if ar else passage["text"])
