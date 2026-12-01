"""Write the 20 competency queries as .rq files (one per question)."""
import os, re, sys

P = {
    "iof": "https://spec.industrialontologies.org/ontology/construct/",
    "iof-ind": "https://spec.industrialontologies.org/ontology/individual/",
    "bfo": "http://purl.obolibrary.org/obo/",
    "ex": "http://example.org/sc/",
    "qudt": "http://qudt.org/schema/qudt/",
    "unit": "http://qudt.org/vocab/unit/",
    "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
    "xsd": "http://www.w3.org/2001/XMLSchema#",
}

# Reusable fragments -------------------------------------------------------
# number of whole days in a duration; works for rdflib ("P5DT3H") and GraphDB ("P0Y0M5DT3H0M0.000S")
DAYS = 'xsd:integer(REPLACE(STR({a} - {b}), "^.*[^0-9]([0-9]+)D.*$", "$1"))'
# weight measured at a ship-from location (dispatch) or ship-to location (receipt)
WEIGHT = """
  ?{mp} iof:occursAt ?{site} ; iof:hasOutput ?{rec} .
  ?{site} a iof:{loc} .
  ?{rec} iof:isAbout ?lot ; iof:describes ?{w} ; bfo:BFO_0000110 ?{v} .
  ?lot a iof:Lot .
  ?{w} a ex:Weight .
  ?{v} iof:hasSimpleExpressionValue ?{kg} ; qudt:hasUnit unit:KiloGM ."""
DISPATCH = WEIGHT.format(mp="wm", site="ws", rec="wr", w="w", v="wv", kg="kg", loc="ShipFromLocation")
RECEIVED = WEIGHT.format(mp="rm", site="rs", rec="rr", w="w2", v="rv", kg="rkg", loc="ShipToLocation")
# start/end time of a process ?p
TIMES = """
  ?{p} bfo:BFO_0000199 ?{p}TR .
  ?{p}TR bfo:BFO_0000222/iof:hasValueExpressionAtAllTimes/iof:hasDateTimeInstantValue ?{s} ;
        bfo:BFO_0000224/iof:hasValueExpressionAtAllTimes/iof:hasDateTimeInstantValue ?{e} ."""
TRANSPORT = """
  ?tp a iof:TransportProcess ; bfo:BFO_0000057 ?shp ;
      iof:startsAt ?from ; iof:endsAt ?to ; iof:hasAgent ?carrierOrg .
  ?shp a iof:Shipment ; bfo:BFO_0000178 ?lot ."""

Q = [
("Which organizations are suppliers? (No one is asserted as a Supplier: the reasoner infers it from the supplier role. Carriers count too, because Carrier is a subclass of Supplier.)",
"""SELECT ?supplier ?isCarrier WHERE {
  ?s a iof:Supplier ; rdfs:label ?supplier .
  BIND(EXISTS { ?s a iof:Carrier } AS ?isCarrier)
} ORDER BY ?supplier"""),

("What is the 6-digit NAICS code and industry title of every company?",
"""SELECT ?company ?naicsCode ?industry WHERE {
  ?c iof:classifies ?org ; iof:prescribedBy iof:NAICS2022Scheme ;
     iof:designatedBy/iof:hasTextValue ?naicsCode ; rdfs:label ?industry .
  iof:NAICSNationalIndustryLevel iof:categorizes ?c .
  ?org a iof:BusinessOrganization ; rdfs:label ?company .
} ORDER BY ?naicsCode"""),

("Which companies belong to the NAICS Manufacturing sector (31-33)? (Only 6-digit codes are asserted. IOF's 'specializes' axioms let the reasoner infer that the sector classifier 31-33 also classifies them.)",
"""SELECT ?company ?naicsCode WHERE {
  ?sector iof:designatedBy/iof:hasTextValue "31-33" ; iof:classifies ?org .
  ?org a iof:BusinessOrganization ; rdfs:label ?company .
  ?c iof:classifies ?org ; iof:designatedBy/iof:hasTextValue ?naicsCode .
  iof:NAICSNationalIndustryLevel iof:categorizes ?c .
} ORDER BY ?company"""),

("How many companies are in each NAICS subsector (3-digit), and in which roles (supplier, customer, carrier)?",
"""SELECT ?subsectorCode ?subsector (COUNT(DISTINCT ?org) AS ?companies) (GROUP_CONCAT(DISTINCT ?kind; separator=", ") AS ?roles) WHERE {
  iof:NAICSSubSectorLevel iof:categorizes ?sub .
  ?sub iof:classifies ?org ; rdfs:label ?subsector ; iof:designatedBy/iof:hasTextValue ?subsectorCode .
  FILTER(STRLEN(?subsectorCode) = 3)   # IOF's chain 'categorizes o generalizes' also puts 6-digit codes under the subsector level
  ?org a iof:BusinessOrganization .
  VALUES (?cls ?kind) { (iof:Carrier "carrier") (iof:Customer "customer") (iof:Shipper "supplier") }
  ?org a ?cls .
} GROUP BY ?subsectorCode ?subsector ORDER BY ?subsectorCode"""),

("Which carriers moved shipments, what is their NAICS code, which transport mode did they use, and how many shipments did each move?",
"""SELECT ?carrier ?naicsCode ?mode (COUNT(?tp) AS ?shipments) WHERE {
  ?tp a iof:TransportProcess ; iof:hasAgent ?c .
  ?c a iof:Carrier ; rdfs:label ?carrier .
  ?n iof:classifies ?c ; iof:designatedBy/iof:hasTextValue ?naicsCode .
  iof:NAICSNationalIndustryLevel iof:categorizes ?n .
  ?m a iof:TransportationModeClassifier ; iof:classifies ?tp ; rdfs:label ?mode . FILTER(LANG(?mode) != "")
} GROUP BY ?carrier ?naicsCode ?mode ORDER BY ?carrier"""),

("List every shipment with its lot ID, product, supplier, ship-from location and ship-to location.",
"""SELECT ?shipment ?lotId ?product ?supplier ?shipFrom ?shipTo WHERE {""" + TRANSPORT + """
  ?shp rdfs:label ?shipment .
  ?lot iof:designatedBy/iof:hasTextValue ?lotId ; iof:ownedBy/rdfs:label ?supplier .
  ?pc iof:classifies ?lot ; rdfs:label ?product .
  ?from a iof:ShipFromLocation ; rdfs:label ?shipFrom .
  ?to a iof:ShipToLocation ; rdfs:label ?shipTo .
} ORDER BY ?lotId"""),

("What was the dispatch weight (kg) of each lot, measured at its ship-from location, and when was it weighed?",
"""SELECT ?lotId ?kg ?unit ?weighedAt ?site WHERE {""" + DISPATCH + TIMES.format(p="wm", s="weighedAt", e="wEnd") + """
  ?lot iof:designatedBy/iof:hasTextValue ?lotId .
  ?wv qudt:hasUnit/qudt:symbol ?unit .
  ?ws rdfs:label ?site .
} ORDER BY ?lotId"""),

("What is the total dispatched weight per supplier and product?",
"""SELECT ?supplier ?product (COUNT(?lot) AS ?lots) (SUM(?kg) AS ?totalKg) WHERE {""" + DISPATCH + """
  ?lot iof:ownedBy/rdfs:label ?supplier .
  ?pc iof:classifies ?lot ; rdfs:label ?product .
} GROUP BY ?supplier ?product ORDER BY DESC(?totalKg)"""),

("What total weight did each customer receive, according to the weighing done in the appraisal at its ship-to location?",
"""SELECT ?customer (COUNT(?lot) AS ?lots) (SUM(?rkg) AS ?receivedKg) WHERE {""" + RECEIVED + """
  ?rcv a iof:LogisticsReceivingProcess ; bfo:BFO_0000117 ?rm ; iof:hasAgent ?c .
  ?c a iof:Customer ; rdfs:label ?customer .
} GROUP BY ?customer ORDER BY ?customer"""),

("Which lots lost more than 1% of their weight between dispatch and receipt?",
"""SELECT ?lotId ?supplier ?kg ?rkg ?lossPct WHERE {""" + DISPATCH + RECEIVED + """
  ?lot iof:designatedBy/iof:hasTextValue ?lotId ; iof:ownedBy/rdfs:label ?supplier .
  BIND(ROUND(1000 * (?kg - ?rkg) / ?kg) / 10 AS ?lossPct)
  FILTER(?lossPct > 1)
} ORDER BY DESC(?lossPct)"""),

("How many days did each shipment spend in transit, and by which transport mode?",
"""SELECT ?shipment ?mode ?departed ?arrived ?days WHERE {""" + TRANSPORT + TIMES.format(p="tp", s="departed", e="arrived") + """
  ?shp rdfs:label ?shipment .
  ?m a iof:TransportationModeClassifier ; iof:classifies ?tp ; rdfs:label ?mode . FILTER(LANG(?mode) != "")
  BIND(""" + DAYS.format(a="?arrived", b="?departed") + """ AS ?days)
} ORDER BY DESC(?days)"""),

("Which road shipments were late (more than 5 days in transit), grouped by supplier?",
"""SELECT ?supplier (COUNT(?shp) AS ?lateShipments) (GROUP_CONCAT(?lotId; separator=", ") AS ?lots) WHERE {""" + TRANSPORT + TIMES.format(p="tp", s="departed", e="arrived") + """
  iof-ind:RoadTransportMode iof:classifies ?tp .
  ?lot iof:designatedBy/iof:hasTextValue ?lotId ; iof:ownedBy/rdfs:label ?supplier .
  FILTER(""" + DAYS.format(a="?arrived", b="?departed") + """ > 5)
} GROUP BY ?supplier ORDER BY DESC(?lateShipments)"""),

("Which advance shipment notices (ASNs) were issued: for which shipment, from which supplier, to which buyer, and when?",
"""SELECT ?asnNumber ?shipment ?supplier ?buyer ?issued WHERE {
  ?asn a iof:AdvanceShipmentNotice ; iof:designatedBy/iof:hasTextValue ?asnNumber ;
       iof:isAbout ?shp , ?s , ?b ; iof:isOutputOf ?prep .
  ?shp a iof:Shipment ; rdfs:label ?shipment .
  ?s a iof:Shipper ; rdfs:label ?supplier .
  ?b a iof:Buyer ; rdfs:label ?buyer .""" + TIMES.format(p="prep", s="prepStart", e="issued") + """
} ORDER BY ?issued"""),

("Which shipments arrived without any advance shipment notice?",
"""SELECT ?shipment ?supplier ?shipTo WHERE {""" + TRANSPORT + """
  ?shp rdfs:label ?shipment .
  ?lot iof:ownedBy/rdfs:label ?supplier .
  ?to rdfs:label ?shipTo .
  FILTER NOT EXISTS { ?asn a iof:AdvanceShipmentNotice ; iof:isAbout ?shp }
}"""),

("On average, how many days before arrival does each supplier send its ASN? (ASN lead time = from the end of shipment preparation, when the ASN is output, to the end of transport.)",
"""SELECT ?supplier (COUNT(?asn) AS ?asns) (AVG(?leadDays) AS ?avgLeadDays) (MIN(?leadDays) AS ?minLeadDays) WHERE {
  ?asn a iof:AdvanceShipmentNotice ; iof:isOutputOf ?prep ; iof:isAbout ?shp .
  ?prep iof:hasAgent/rdfs:label ?supplier .
  ?tp a iof:TransportProcess ; bfo:BFO_0000057 ?shp .""" + TIMES.format(p="prep", s="ps", e="issued") + TIMES.format(p="tp", s="departed", e="arrived") + """
  BIND(""" + DAYS.format(a="?arrived", b="?issued") + """ AS ?leadDays)
} GROUP BY ?supplier ORDER BY ?supplier"""),

("Trace lot LOT-20260003 from end to end: shipment, ASN, carrier, vehicle, ship-from GLN, ship-to location, receiver and goods receipt number.",
"""SELECT ?shipment ?asnNumber ?carrier ?vehicle ?shipFromGLN ?shipTo ?receiver ?goodsReceipt WHERE {
  ?lot iof:designatedBy/iof:hasTextValue "LOT-20260003" .""" + TRANSPORT + """
  ?shp rdfs:label ?shipment .
  ?carrierOrg rdfs:label ?carrier .
  ?tp bfo:BFO_0000057 ?veh . ?veh a iof:PieceOfTransportEquipment ; rdfs:label ?vehicle .
  ?from iof:designatedBy ?gln . ?gln a iof:GlobalLocationNumber ; iof:hasTextValue ?shipFromGLN .
  ?to rdfs:label ?shipTo .
  ?rcv a iof:ReceivingProcess ; bfo:BFO_0000057 ?shp ; iof:hasAgent/rdfs:label ?receiver .
  ?gr a iof:GoodsReceipt ; iof:describes ?rcv ; iof:designatedBy/iof:hasTextValue ?goodsReceipt .
  OPTIONAL { ?asn a iof:AdvanceShipmentNotice ; iof:isAbout ?shp ; iof:designatedBy/iof:hasTextValue ?asnNumber }
}"""),

("Which shipping lanes (ship-from GLN to ship-to GLN) are used, with how many shipments and how much weight?",
"""SELECT ?shipFrom ?fromGLN ?shipTo ?toGLN (COUNT(?shp) AS ?shipments) (SUM(?kg) AS ?totalKg) WHERE {""" + TRANSPORT + DISPATCH + """
  ?from a iof:ShipFromLocation ; rdfs:label ?shipFrom ; iof:designatedBy ?g1 .
  ?g1 a iof:GlobalLocationNumber ; iof:hasTextValue ?fromGLN .
  ?to a iof:ShipToLocation ; rdfs:label ?shipTo ; iof:designatedBy ?g2 .
  ?g2 a iof:GlobalLocationNumber ; iof:hasTextValue ?toGLN .
} GROUP BY ?shipFrom ?fromGLN ?shipTo ?toGLN ORDER BY DESC(?shipments)"""),

("What does the supply network look like: for each supplier-buyer pair, how many purchase orders, how many lots, and how many kg?",
"""SELECT ?supplier ?buyer (COUNT(DISTINCT ?po) AS ?purchaseOrders) (COUNT(DISTINCT ?lot) AS ?lots) (SUM(?kg) AS ?totalKg) WHERE {
  ?rel a iof:SupplyRelationship ; iof:prescribedBy ?po ;
       iof:dependsOnSupplier/rdfs:label ?supplier ;
       iof:dependsOnBuyer/rdfs:label ?buyer ;
       iof:dependsOnProduct ?lot .
  ?po a iof:PurchaseOrder .""" + DISPATCH + """
} GROUP BY ?supplier ?buyer ORDER BY ?supplier ?buyer"""),

("How many trips did each vehicle make, and for which carrier?",
"""SELECT ?vehicle ?carrier (COUNT(DISTINCT ?tp) AS ?trips) WHERE {
  ?v a iof:PieceOfTransportEquipment ; rdfs:label ?vehicle ; bfo:BFO_0000056 ?tp .
  ?tp a iof:TransportProcess ; iof:hasAgent/rdfs:label ?carrier .
} GROUP BY ?vehicle ?carrier ORDER BY DESC(?trips)"""),

("Which suppliers delivered to Beta Motors' Detroit receiving dock in October 2026, which products, and how much weight?",
"""SELECT ?supplier ?product (COUNT(?shp) AS ?deliveries) (SUM(?kg) AS ?totalKg) WHERE {""" + TRANSPORT + TIMES.format(p="tp", s="departed", e="arrived") + DISPATCH + """
  ?to rdfs:label "Beta Motors Detroit receiving dock" .
  ?lot iof:ownedBy/rdfs:label ?supplier .
  ?pc iof:classifies ?lot ; rdfs:label ?product .
  FILTER(?arrived >= "2026-10-01T00:00:00"^^xsd:dateTime && ?arrived < "2026-11-01T00:00:00"^^xsd:dateTime)
} GROUP BY ?supplier ?product ORDER BY ?supplier"""),
]


def write(outdir):
    os.makedirs(outdir, exist_ok=True)
    for i, (question, body) in enumerate(Q, 1):
        used = [p for p in P if re.search(r"(?<![\w-])" + re.escape(p) + ":", body)]
        text = f"# Q{i:02d}. {question}\n" + "\n".join(f"PREFIX {p}: <{P[p]}>" for p in used) + "\n\n" + body.strip() + "\n"
        slug = re.sub(r"[^a-z0-9]+", "-", question.lower().split("?")[0])[:45].strip("-")
        with open(os.path.join(outdir, f"Q{i:02d}-{slug}.rq"), "w") as f:
            f.write(text)
    print(f"wrote {len(Q)} queries to {outdir}")


if __name__ == "__main__":
    write(sys.argv[1] if len(sys.argv) > 1 else "queries")
