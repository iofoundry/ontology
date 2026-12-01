"""Synthetic supply chain dataset aligned to IOF Supply Chain 202604 (v2).

Rules followed
--------------
* Only properties that exist in BFO 2020 / IOF Core / IOF Supply Chain are used.
  The ex: namespace holds individuals, plus one class (ex:Weight, a BFO quality),
  because IOF has no weight/mass class yet.
* Role pattern: data states the basic type + the role; the reasoner infers
  Supplier, Customer, Buyer, Consignee, Shipper, Carrier, Shipment, Lot, ...
* Weight: lot --hasQuality--> weight (ex:Weight, a bfo:quality).
  A MeasurementProcess outputs a MeasurementInformationContentEntity that
  isAbout the lot, describes the weight, and has as part a MeasuredValueExpression
  (isMeasuredValueOfAtSomeTime the weight, hasSimpleExpressionValue 4500.0).
  The value expression qudt:hasUnit unit:KiloGM (QUDT).
* Time: process --occupiesTemporalRegion--> one-dimensional temporal region
  --hasFirstInstant/hasLastInstant--> temporal instant
  --hasValueExpressionAtAllTimes--> TemporalInstantValueExpression
  --hasDateTimeInstantValue--> xsd:dateTime
* NAICS: NAICSClassifier classifies the organization, is prescribedBy
  iof:NAICS2022Scheme, is designatedBy a NAICSCodeIdentifier (6 digits), is
  categorizedBy the NAICS level, and specializes its subsector and sector.
* ASN: AdvanceShipmentNotice isAbout shipment, supplier and buyer, and is output
  of the ShipmentPreparationProcess, which precedes the ArrivalProcess.
* Ship-from / ship-to: geospatial sites with ShipFromLocationRole /
  ShipToLocationRole, site of the shipment preparation / receiving processes,
  each designated by a (synthetic) GS1 Global Location Number.

usage: python generate_data.py [out.ttl]
"""
import os
import random
import sys
from datetime import datetime, timedelta

from rdflib import Graph, Literal, Namespace, OWL, RDF, RDFS, XSD

random.seed(7)

IOF = Namespace("https://spec.industrialontologies.org/ontology/construct/")
IND = Namespace("https://spec.industrialontologies.org/ontology/individual/")
BFO = Namespace("http://purl.obolibrary.org/obo/")
EX = Namespace("http://example.org/sc/")
QUDT = Namespace("http://qudt.org/schema/qudt/")
UNIT = Namespace("http://qudt.org/vocab/unit/")

# BFO terms by readable name
MATERIAL_ENTITY = BFO.BFO_0000040
QUALITY = BFO.BFO_0000019
TEMPORAL_INTERVAL = BFO.BFO_0000038          # one-dimensional temporal region
TEMPORAL_INSTANT = BFO.BFO_0000203
HAS_PARTICIPANT = BFO.BFO_0000057            # has participant at some time
HAS_PART_SOME_TIME = BFO.BFO_0000178         # has continuant part at some time
HAS_PART_ALL_TIMES = BFO.BFO_0000110         # has continuant part at all times
HAS_OCCURRENT_PART = BFO.BFO_0000117
PRECEDES = BFO.BFO_0000063
OCCUPIES_TR = BFO.BFO_0000199                # occupies temporal region
FIRST_INSTANT = BFO.BFO_0000222              # has first instant
LAST_INSTANT = BFO.BFO_0000224               # has last instant

g = Graph()
for p, n in [("qudt", QUDT), ("unit", UNIT), ("iof", IOF), ("iof-ind", IND), ("bfo", BFO), ("ex", EX), ("owl", OWL), ("xsd", XSD)]:
    g.bind(p, n)

# The one application-level class: weight is a BFO quality.
g.add((EX.Weight, RDF.type, OWL.Class))
g.add((EX.Weight, RDFS.subClassOf, QUALITY))
g.add((EX.Weight, RDFS.label, Literal("weight", lang="en")))


def ind(local, *types, label=None):
    node = EX[local]
    g.add((node, RDF.type, OWL.NamedIndividual))
    for t in types:
        g.add((node, RDF.type, t))
    if label:
        g.add((node, RDFS.label, Literal(label)))
    return node


def role(bearer, role_cls, name):
    r = ind(f"{bearer.split('/')[-1]}_{name}", role_cls)
    g.add((bearer, IOF.hasRole, r))
    return r


def identifier(of, cls, value, local=None):
    i = ind(local or f"{of.split('/')[-1]}_id", cls)
    g.add((i, IOF.hasTextValue, Literal(value)))
    g.add((of, IOF.designatedBy, i))
    return i


def instant(local, when):
    t = ind(local, TEMPORAL_INSTANT)
    v = ind(local + "_value", IOF.TemporalInstantValueExpression)
    g.add((t, IOF.hasValueExpressionAtAllTimes, v))
    g.add((v, IOF.hasDateTimeInstantValue, Literal(when, datatype=XSD.dateTime)))
    return t


def during(process, start, end):
    """process occupies an interval from start to end."""
    local = process.split('/')[-1]
    tr = ind(local + "_interval", TEMPORAL_INTERVAL)
    g.add((process, OCCUPIES_TR, tr))
    g.add((tr, FIRST_INSTANT, instant(local + "_start", start)))
    g.add((tr, LAST_INSTANT, instant(local + "_end", end)))


# QUDT unit: kilogram, related to value expressions with qudt:hasUnit.
# (Declared here so the data is self-contained; see cache/QUDT for the schema.)
g.add((QUDT.hasUnit, RDF.type, OWL.ObjectProperty))
g.add((QUDT.Unit, RDF.type, OWL.Class))
KG = UNIT.KiloGM
g.add((KG, RDF.type, OWL.NamedIndividual)); g.add((KG, RDF.type, QUDT.Unit))
g.add((KG, RDFS.label, Literal("Kilogram", lang="en")))
g.add((KG, QUDT.symbol, Literal("kg")))


def measure_weight(local, process_cls, lot, weight_q, kg, agent, site, when):
    """Weighing (or appraisal) process -> measurement ICE -> measured value."""
    mp = ind(local, process_cls)
    g.add((mp, HAS_PARTICIPANT, lot))
    g.add((mp, IOF.hasInput, lot))
    g.add((mp, IOF.hasAgent, agent))
    g.add((mp, IOF.occursAt, site))
    during(mp, when, when + timedelta(minutes=20))
    mice = ind(local + "_record", IOF.MeasurementInformationContentEntity)
    g.add((mp, IOF.hasOutput, mice))
    g.add((mice, IOF.isAbout, lot))
    g.add((mice, IOF.describes, weight_q))
    mve = ind(local + "_value", IOF.MeasuredValueExpression)
    g.add((mice, HAS_PART_ALL_TIMES, mve))
    g.add((mve, IOF.isMeasuredValueOfAtSomeTime, weight_q))
    g.add((mve, IOF.hasSimpleExpressionValue, Literal(round(kg, 1), datatype=XSD.decimal)))
    g.add((mve, QUDT.hasUnit, KG))
    return mp


# ---- NAICS 2022 classifiers ---------------------------------------------
NAICS = {  # code: title  (2-digit sectors given as ranges)
    "31-33": "Manufacturing",
    "48-49": "Transportation and Warehousing",
    "325": "Chemical Manufacturing",
    "331": "Primary Metal Manufacturing",
    "335": "Electrical Equipment, Appliance, and Component Manufacturing",
    "336": "Transportation Equipment Manufacturing",
    "483": "Water Transportation",
    "484": "Truck Transportation",
    "325211": "Plastics Material and Resin Manufacturing",
    "331110": "Iron and Steel Mills and Ferroalloy Manufacturing",
    "331315": "Aluminum Sheet, Plate, and Foil Manufacturing",
    "335220": "Major Household Appliance Manufacturing",
    "336110": "Automobile and Light Duty Motor Vehicle Manufacturing",
    "483111": "Deep Sea Freight Transportation",
    "484121": "General Freight Trucking, Long-Distance, Truckload",
}
LEVEL = {2: IOF.NAICSSectorLevel, 3: IOF.NAICSSubSectorLevel, 6: IOF.NAICSNationalIndustryLevel}
naics = {}
for code, title in NAICS.items():
    c = ind(f"naics_{code.replace('-', '_')}", IOF.NAICSClassifier, label=f"{title} (NAICS {code})")
    g.add((c, IOF.prescribedBy, IOF.NAICS2022Scheme))
    identifier(c, IOF.NAICSCodeIdentifier, code)
    g.add((LEVEL[2 if "-" in code else len(code)], IOF.categorizes, c))
    naics[code] = c
sector_of = {"3": "31-33", "4": "48-49"}
for code, c in naics.items():
    if len(code) == 6:
        g.add((c, IOF.specializes, naics[code[:3]]))
    if len(code) == 3:
        g.add((c, IOF.specializes, naics[sector_of[code[0]]]))

# ---- Organizations --------------------------------------------------------
def org(local, name, naics_code, roles):
    o = ind(local, IOF.BusinessOrganization, label=name)
    g.add((naics[naics_code], IOF.classifies, o))
    for cls, nm in roles:
        role(o, cls, nm)
    return o

SUPPLIER_ROLES = [(IOF.SupplierRole, "supplierRole"), (IOF.ConsignorRole, "consignorRole")]
CUSTOMER_ROLES = [(IOF.CustomerRole, "customerRole"), (IOF.BuyerRole, "buyerRole"),
                  (IOF.ConsigneeRole, "consigneeRole"), (IOF.RecipientRole, "recipientRole")]
CARRIER_ROLES = [(IOF.TransportationServiceProviderRole, "tspRole")]

acme = org("acmeSteel", "Acme Steel", "331110", SUPPLIER_ROLES)
nordic = org("nordicAlloys", "Nordic Alloys", "331315", SUPPLIER_ROLES)
delta = org("deltaPlastics", "Delta Plastics", "325211", SUPPLIER_ROLES)
beta = org("betaMotors", "Beta Motors", "336110", CUSTOMER_ROLES)
gamma = org("gammaAppliances", "Gamma Appliances", "335220", CUSTOMER_ROLES)
fastfreight = org("fastFreight", "FastFreight Logistics", "484121", CARRIER_ROLES)
oceanlink = org("oceanLink", "OceanLink Shipping", "483111", CARRIER_ROLES)

# ---- Sites (ship-from / ship-to) with synthetic GLNs -----------------------
def site(local, name, gln, role_cls, role_name):
    s = ind(local, IOF.GeospatialSite, label=name)
    role(s, role_cls, role_name)
    role(s, IOF.SupplyChainNodeRole, "nodeRole")
    gl = identifier(s, IOF.GlobalLocationNumber, gln)
    g.add((gl, IOF.prescribedBy, IND.GLNScheme))
    return s

plant = {
    acme: site("site_pittsburgh", "Acme Steel Pittsburgh plant", "0614141000012", IOF.ShipFromLocationRole, "shipFromRole"),
    nordic: site("site_oslo", "Nordic Alloys Oslo plant", "7080000000014", IOF.ShipFromLocationRole, "shipFromRole"),
    delta: site("site_houston", "Delta Plastics Houston plant", "0614141000029", IOF.ShipFromLocationRole, "shipFromRole"),
}
dock = {
    beta: site("site_detroit", "Beta Motors Detroit receiving dock", "0614141000036", IOF.ShipToLocationRole, "shipToRole"),
    gamma: site("site_louisville", "Gamma Appliances Louisville receiving dock", "0614141000043", IOF.ShipToLocationRole, "shipToRole"),
}

# ---- Vehicles -------------------------------------------------------------
def vehicle(local, name):
    v = ind(local, IOF.MaterialArtifact, label=name)
    role(v, IOF.TransportEquipmentRole, "teRole")
    role(v, IOF.MeansOfTransportRole, "motRole")
    f = ind(local + "_transportFunction", IOF.MaterialTransportFunction)
    g.add((v, IOF.hasFunction, f))
    return v

trucks = [vehicle(f"truck{n}", f"Truck {n}") for n in range(1, 4)]
vessel = vehicle("vessel1", "MV Nordic Star")

# ---- Products (classifiers) ----------------------------------------------
product_of = {
    acme: ind("product_steelCoil", IOF.Classifier, label="steel coil"),
    nordic: ind("product_aluminiumSheet", IOF.Classifier, label="aluminium sheet"),
    delta: ind("product_polymerPellets", IOF.Classifier, label="polymer pellets"),
}

# ---- Orders, shipments and their processes -------------------------------
N_POS = int(os.environ.get("N_POS", 10))
NO_ASN = {5, 12}                      # these shipments get no ASN (for Q13)
plan = [(acme, beta), (acme, gamma), (nordic, beta), (delta, gamma), (delta, beta)]
start = datetime(2026, 10, 1, 8, 0)
n = 0
for po_no in range(1, N_POS + 1):
    sup, cust = plan[(po_no - 1) % len(plan)] if po_no <= len(plan) else (random.choice(list(plant)), random.choice(list(dock)))
    po = ind(f"po{po_no}", IOF.PurchaseOrder, label=f"PO-{1000 + po_no}")
    identifier(po, IOF.Identifier, f"PO-{1000 + po_no}")
    g.add((po, IOF.isAbout, sup)); g.add((po, IOF.isAbout, cust))
    rel = ind(f"supplyRel{po_no}", IOF.SupplyRelationship)
    g.add((rel, IOF.prescribedBy, po))
    g.add((rel, IOF.dependsOnSupplier, sup))
    g.add((rel, IOF.dependsOnBuyer, cust))

    for _ in range(random.randint(1, 3)):
        n += 1
        maritime = sup is nordic
        carrier = oceanlink if maritime else fastfreight
        veh = vessel if maritime else random.choice(trucks)

        # lot with its weight quality
        lot = ind(f"lot{n}", MATERIAL_ENTITY, label=f"{g.value(product_of[sup], RDFS.label)} lot {n}")
        role(lot, IOF.MaterialProductRole, "productRole")
        role(lot, IOF.LotRole, "lotRole")
        identifier(lot, IOF.LotIdentifier, f"LOT-2026{n:04d}")
        g.add((product_of[sup], IOF.classifies, lot))
        g.add((lot, IOF.ownedBy, sup))
        g.add((rel, IOF.dependsOnProduct, lot))
        wq = ind(f"lot{n}_weight", EX.Weight)
        g.add((lot, IOF.hasQuality, wq))

        dep = start + timedelta(days=random.randint(0, 45), hours=random.randint(0, 8))
        if maritime:
            transit = timedelta(days=random.randint(9, 13))
        else:
            late = random.random() < 0.25
            transit = timedelta(days=random.randint(1, 4) + (random.randint(3, 5) if late else 0), hours=random.randint(0, 6))
        arr = dep + transit
        prep_start = dep - timedelta(days=1, hours=4)

        kg = random.uniform(800, 9000)
        measure_weight(f"weighing{n}", IOF.MeasurementProcess, lot, wq, kg, sup, plant[sup], prep_start)

        # shipment preparation -> shipment (+ ASN)
        shp = ind(f"shipment{n}", MATERIAL_ENTITY, label=f"Shipment {n}")
        role(shp, IOF.ShipmentRole, "shipmentRole")
        g.add((shp, HAS_PART_SOME_TIME, lot))
        g.add((sup, IOF.owns, shp))
        prep = ind(f"shipmentPrep{n}", IOF.ShipmentPreparationProcess)
        for x in (lot, sup):
            g.add((prep, HAS_PARTICIPANT, x))
        g.add((prep, IOF.hasAgent, sup))
        g.add((prep, IOF.hasSpecifiedOutput, shp))
        g.add((prep, IOF.occursAt, plant[sup]))
        during(prep, prep_start, dep - timedelta(hours=2))
        cons = ind(f"consigning{n}", IOF.ConsigningProcess)
        g.add((cons, IOF.hasAgent, sup)); g.add((cons, HAS_PARTICIPANT, shp))

        # transport with departure / arrival parts
        tp = ind(f"transport{n}", IOF.TransportProcess)
        g.add((IND.MaritimeTransportMode if maritime else IND.RoadTransportMode, IOF.classifies, tp))
        g.add((tp, HAS_PARTICIPANT, shp)); g.add((tp, HAS_PARTICIPANT, veh))
        g.add((tp, IOF.hasAgent, carrier))
        g.add((tp, IOF.startsAt, plant[sup])); g.add((tp, IOF.endsAt, dock[cust]))
        during(tp, dep, arr)
        dp = ind(f"departure{n}", IOF.DepartureProcess)
        ap = ind(f"arrival{n}", IOF.ArrivalProcess)
        for p in (dp, ap):
            g.add((tp, HAS_OCCURRENT_PART, p)); g.add((p, HAS_PARTICIPANT, shp))
        g.add((dp, IOF.occursAt, plant[sup])); g.add((ap, IOF.occursAt, dock[cust]))
        g.add((prep, PRECEDES, ap))

        if n not in NO_ASN:
            asn = ind(f"asn{n}", IOF.AdvanceShipmentNotice, label=f"ASN-2026{n:04d}")
            identifier(asn, IOF.Identifier, f"ASN-2026{n:04d}")
            for x in (shp, sup, cust):
                g.add((asn, IOF.isAbout, x))
            g.add((asn, IOF.isOutputOf, prep))

        # receiving at the ship-to location, with appraisal (re-weighing) and goods receipt
        rcv = ind(f"receiving{n}", IOF.LogisticsReceivingProcess)
        g.add((rcv, HAS_PARTICIPANT, shp)); g.add((rcv, HAS_PARTICIPANT, lot))
        g.add((rcv, IOF.hasAgent, cust))
        g.add((rcv, IOF.occursAt, dock[cust]))
        during(rcv, arr + timedelta(minutes=30), arr + timedelta(hours=3))
        loss = random.uniform(0.02, 0.05) if random.random() < 0.15 else random.uniform(0, 0.004)
        appr = measure_weight(f"appraisal{n}", IOF.AppraisalProcess, lot, wq, kg * (1 - loss), cust, dock[cust], arr + timedelta(hours=1))
        g.add((rcv, HAS_OCCURRENT_PART, appr))
        gr = ind(f"goodsReceipt{n}", IOF.GoodsReceipt, label=f"GR-2026{n:04d}")
        identifier(gr, IOF.Identifier, f"GR-2026{n:04d}")
        g.add((gr, IOF.describes, rcv)); g.add((gr, IOF.isOutputOf, appr))

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "data.ttl"
    g.serialize(out, format="turtle")
    print(f"wrote {len(g)} triples, {n} shipments -> {out}")
