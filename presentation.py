"""Bilingual presentation of structured analysis records."""
from html import escape

LAYERS = {"Schools":"المدارس","Health":"الخدمات الصحية","Parks":"الحدائق",
          "Roads":"الطرق","Buildings":"المباني","Planned land use":"استعمالات الأراضي المخططة"}
FIELDS = {
 "rank":("Rank","الترتيب"),"geography":("Locality / area","التجمع / المنطقة"),
 "geography_type":("Published geography","المستوى الجغرافي"),"code":("PCBS code","رمز الإحصاء"),
 "start_year":("Start year","سنة البداية"),"end_year":("End year","سنة النهاية"),
 "start_population":("Start projection","التقدير في البداية"),"value":("Published value","القيمة المنشورة"),
 "absolute_growth":("Growth (people)","النمو (نسمة)"),"percentage_growth":("Growth (%)","النمو (%)"),
 "period":("Reference period","الفترة المرجعية"),"threshold_m":("Threshold (m)","العتبة (م)"),
 "area_m2":("Area (m²)","المساحة (م²)"),"dunams":("Area (dunams)","المساحة (دونم)"),
 "percent_of_study_area":("Study area (%)","حصة نطاق الدراسة (%)"),
 "uncovered_residential_m2":("Outside buffers (m²)","خارج النطاقات (م²)"),
 "category":("Category","الفئة"),"designation":("Planning designation","التصنيف التخطيطي"),
 "LAND_USE_TXT":("Planning designation","التصنيف التخطيطي"),"name":("Name","الاسم"),"name_ar":("Arabic name","الاسم بالعربية"),
 "mapped_count":("Mapped count","العدد على الخريطة"),"length_km":("Length (km)","الطول (كم)"),
 "distance_m":("Straight-line distance (m)","مسافة الخط المستقيم (م)"),
 "network_distance_m":("Walking network distance (m)","مسافة المشي على الشبكة (م)"),
 "origin_snap_m":("Start gap (m)","الفجوة عند البداية (م)"),
 "destination_snap_m":("Facility gap (m)","الفجوة عند المرفق (م)"),
 "facility_type":("Facility type","نوع المرفق"),"data_type":("Data type","نوع البيانات"),
 "unit":("Unit","الوحدة"),"indicator":("Indicator","المؤشر"),"published":("Publication date","تاريخ النشر"),
 "source_table":("Source table","جدول المصدر"),"pdf_page":("PDF page","صفحة الملف"),
 "occupied_units":("Occupied housing units","المساكن المأهولة"),"apartments":("Occupied apartments","الشقق المأهولة"),
 "population":("Population","السكان"),"numerator":("Count / area","العدد / المساحة"),
 "osm_id":("OpenStreetMap ID","معرّف OpenStreetMap"),"mapped_buildings":("Mapped buildings","المباني على الخريطة"),
 "age_5_9":("Ages 5–9","الأعمار 5–9"),"age_10_14":("Ages 10–14","الأعمار 10–14"),
 "residential_m2":("Planned residential (m²)","السكن المخطط (م²)"),
 "footprint_m2":("Mapped footprints (m²)","مساحة المباني المرسومة (م²)"),
 "plan_coverage_pct":("Plan coverage (%)","تغطية المخطط (%)"),
 "footprint_coverage_pct":("Building snapshot coverage (%)","تغطية بيانات المباني (%)"),
 "planned_green_m2":("Planned green space (m²)","المساحة الخضراء المخططة (م²)"),
 "park_overlap_m2":("Overlap with mapped parks (m²)","التقاطع مع الحدائق المرسومة (م²)"),
 "green_m2_per_resident":("Planned green space / resident (m²)","المساحة الخضراء للفرد (م²)"),
 "census_total":("Census population","سكان التعداد"),"layer":("Layer","الطبقة"),"count":("Feature count","عدد المعالم"),
 "available":("Available","متاح"),"radius_m":("Radius (m)","نصف القطر (م)"),
}
VALUES = {
 "school":"مدرسة","hospital":"مستشفى","clinic":"عيادة","park":"حديقة","playground":"ملعب",
 "pharmacy":"صيدلية","residential":"سكني","commercial":"تجاري","green_space":"مساحات خضراء",
 "footway":"ممر مشاة","primary":"طريق رئيسي","secondary":"طريق ثانوي","tertiary":"طريق فرعي",
 "service":"طريق خدمة","living_street":"شارع مشترك","path":"مسار","steps":"درج",
 "trunk":"طريق سريع","unclassified":"طريق غير مصنف","track":"مسار ترابي","residential":"سكني",
 "projection":"تقدير","census":"تعداد","administrative statistics":"إحصاءات إدارية","locality":"تجمع",
 "governorate":"محافظة","persons":"نسمة","students":"طلاب","percent":"نسبة مئوية",
 "population_projection":"الإسقاط السكاني","children_5_14_share":"نسبة السكان بعمر 5–14",
 "occupied_apartment_share":"نسبة الشقق المأهولة","housing units":"وحدة سكنية",
 "basic_stage_enrolment":"الطلبة في المرحلة الأساسية","schools_per_1000":"مدارس لكل ألف نسمة",
 "Outside plan coverage":"خارج تغطية المخطط",
}
WARNINGS = {
 "The official layer is mapped linework. Corridor widths and legal status are unconfirmed.":"تضم الطبقة خطوط طرق مقترحة. لم تُؤكَّد عروض الطرق أو حالتها القانونية.",
 "Census counts apply to whole localities. Spatial measures describe only mapped coverage.":"تخص أرقام التعداد التجمعات كاملةً فيما تصف المساحات نطاق تغطية الخرائط فقط.",
 "Per-resident rates are withheld when the plan covers less than 99.9% of the published locality. Park overlap uses mapped polygon geometry only.":"لا تُحسب حصة الفرد إذا قلّت تغطية المخطط عن 99.9% من التجمع. التقاطع يقتصر على مضلعات الحدائق المرسومة.",
 "OSM records mapped features only. Facility distances are straight-line distances to mapped geometries.":"تعكس البيانات المعالم المسجلة في OpenStreetMap. المسافات إلى المرافق محسوبة بخط مستقيم.",
 "Preliminary screening requires municipal review.":"الفرز أولي ويتطلب مراجعة البلدية.",
 "Growth totals refer to the published localities. Boundary vintage is unconfirmed.":"تخص أرقام النمو التجمعات المنشورة، ولم تُؤكَّد سنة الحدود.",
 "Planning excerpts provide national context; no applicable site-specific siting provision was verified.":"تعرض المقتطفات سياقًا تنظيميًا عامًا. لم يُتحقق من حكم خاص بالموقع.",
 "No applicable planning passage was indexed.":"لا يوجد نص تخطيطي مطابق في الفهرس.",
 "National regulatory context. Applicability to a specific site or local plan must be confirmed by the municipality.":"سياق تنظيمي عام. تؤكد البلدية انطباق الأحكام على الموقع أو المخطط.",
 "The site's designation is a map classification. Its legally applicable plan version and provisions have not been confirmed.":"تصنيف الموقع مستمد من الخريطة، ولم يُتحقق من نسخة المخطط وأحكامه النافذة للموقع.",
 "Verified master-plan land use and a dated facility snapshot are required for this screening.":"يتطلب التحليل طبقة استعمالات مخططة معتمدة وبيانات مرافق مؤرخة.",
 "No connected walking route was found within the mapped network and snap limit.":"لم يُعثر على طريق مشي متصل ضمن الشبكة المرسومة وحد الربط.",
 "Network distance follows mapped links. Snap gaps are reported separately; access and entrances require field checking.":"مسافة المشي تتبع الروابط المرسومة. تُعرض فجوات الربط منفصلة، ويلزم التحقق الميداني من إمكانية الوصول والمداخل.",
 "Select a starting point for walking directions.":"حدد نقطة بداية لمسار المشي.",
 "No verified proposed road corridor or centreline is available in the pilot snapshot.":"لا يتوفر حرم طريق مقترح موثق أو محور له ضمن بيانات النطاق التجريبي.",
 "Draw the site boundary for planned road intersection.":"ارسم حدود الموقع لحساب تقاطعه مع الطرق المخططة.",
 "No verified planning passage matched the municipality and designation.":"لم يُعثر على نص موثق يطابق البلدية والتصنيف.",
 "No planning polygons match the selection. Check coverage.":"لم يُعثر على مضلعات تخطيطية ضمن التحديد. تحقق من تغطية المصدر.",
 "Published locality totals. Compatible mapped boundaries are unavailable.":"الأرقام تخص التجمعات المنشورة. لا تتوفر حدود مكانية متوافقة.",
 "Boundary vintage is unconfirmed. Totals apply to the published localities.":"لم تُؤكَّد سنة الحدود، والأرقام تخص التجمعات المنشورة.",
}

def heading(key,arabic):
    return FIELDS.get(key,(key.replace("_"," ").capitalize(),key.replace("_"," ")))[int(arabic)]

def tables(rows):
    """Return homogeneous panels. Ranking rows retain numeric precision."""
    summaries, rankings, other = [], [], []
    for row in rows:
        if "absolute_growth" in row:
            rankings.append({"rank":len(rankings)+1,**row})
        elif "threshold_m" in row:
            summaries.append(row)
        else:
            other.append(row)
    return [(k,group) for k,group in [("summary",summaries),("rankings",rankings),("detail",other)] if group]

def presentation(rows, arabic):
    keys = [key for key in FIELDS if any(row.get(key) is not None for row in rows)]
    if "absolute_growth" in keys:
        keys = [k for k in ("rank","geography","start_year","end_year","start_population","value",
                            "absolute_growth","percentage_growth","uncovered_residential_m2") if k in keys]
    elif not keys:
        keys = [key for key in rows[0] if isinstance(rows[0][key],(str,int,float,bool))]
    view = []
    for row in rows:
        labels = {}
        for key in keys:
            value = row.get(key)
            if arabic and key=="geography":
                value = row.get("name_ar") or value
            if arabic and isinstance(value,str):
                value = VALUES.get(value,value)
            labels[heading(key,arabic)] = round(value,3) if isinstance(value,float) else value
        view.append(labels)
    return view

def text_html(text):
    """Determine direction from the text itself, including English in Arabic mode."""
    return f'<p dir="auto" class="pal-chat">{escape(text).replace(chr(10),"<br>")}</p>'
