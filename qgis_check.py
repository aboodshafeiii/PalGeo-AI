"""Run with the QGIS python-qgis-ltr.bat launcher."""
import json
from pathlib import Path
from qgis.core import (QgsApplication,QgsGeometry,Qgis,QgsProject,QgsCoordinateReferenceSystem,
                       QgsCoordinateTransform,QgsVectorLayer,QgsRectangle)

def verify():
    site = QgsGeometry.fromWkt("POLYGON((0 0,100 0,100 100,0 100,0 0))")
    point = QgsGeometry.fromWkt("POINT(105 50)")
    school_buffer = point.buffer(50,24)
    other = QgsGeometry.fromWkt("POLYGON((30 20,120 20,120 80,30 80,30 20))")
    road = QgsGeometry.fromWkt("LINESTRING(-10 30,150 30)")
    rows = {"qgis_version":Qgis.QGIS_VERSION,"crs":"EPSG:32636",
            "input":"Synthetic metric fixtures in qgis_check.py",
            "school_buffer_m2":school_buffer.area(),
            "residential_difference_m2":site.difference(school_buffer).area(),
            "intersection_m2":site.intersection(other).area(),
            "site_area_m2":site.area(),
            "school_distance_m":site.distance(point),
            "clipped_road_m":site.intersection(road).length()}
    root=Path(__file__).resolve().parent
    transform = QgsCoordinateTransform(QgsCoordinateReferenceSystem("EPSG:4326"),
                                       QgsCoordinateReferenceSystem("EPSG:32636"),QgsProject.instance())
    study=QgsGeometry.fromRect(QgsRectangle(35.165,31.882,35.229,31.928))
    study.transform(transform)
    roads=QgsVectorLayer(str(root/"data/roads.geojson"),"OSM roads","ogr")
    if roads.isValid():
        length=0.0
        for feature in roads.getFeatures():
            geometry=feature.geometry()
            geometry.transform(transform)
            if geometry.intersects(study):
                length+=geometry.intersection(study).length()
        rows["osm_pilot_road_length_m"]=length
    proposed=QgsVectorLayer(str(root/"data/planned_roads.geojson"),"Official proposed roads","ogr")
    if proposed.isValid():
        pieces=[]
        for feature in proposed.getFeatures():
            geometry=feature.geometry()
            geometry.transform(transform)
            if geometry.intersects(study):
                clipped=geometry.intersection(study)
                if clipped.length()>0:
                    pieces.append(clipped)
        rows["official_proposed_road_length_m"]=QgsGeometry.unaryUnion(pieces).length()
    plan=QgsVectorLayer(str(root/"data/landuse.geojson"),"Planning polygons","ogr")
    schools=QgsVectorLayer(str(root/"data/raw/qgis_schools.geojson"),"Deduplicated OSM schools","ogr")
    if plan.isValid() and schools.isValid():
        parts=[]
        for feature in plan.getFeatures():
            if feature["category"] != "residential":
                continue
            geometry=feature.geometry()
            geometry.transform(transform)
            if geometry.intersects(study):
                parts.append(geometry.intersection(study))
        zones=QgsGeometry.unaryUnion(parts)
        school_geometries=[]
        for feature in schools.getFeatures():
            geometry=feature.geometry()
            geometry.transform(transform)
            if geometry.distance(study) <= 800:
                school_geometries.append(geometry)
        for distance in (500,800):
            union=QgsGeometry.unaryUnion([g.buffer(distance,24) for g in school_geometries
                                         if g.distance(study) <= distance])
            rows[f"local_residential_outside_{distance}_m2"]=zones.difference(union).area()
    Path(__file__).with_name("qgis_reference.json").write_text(json.dumps(rows,indent=2),encoding="utf-8")

if __name__ == "__main__":
    app = QgsApplication([], False)
    app.initQgis()
    try:
        # Layer wrappers and provider iterators are released when verify returns.
        # Native QGIS providers must still be registered while wrappers are alive.
        verify()
    finally:
        QgsProject.instance().clear()
        app.exitQgis()
