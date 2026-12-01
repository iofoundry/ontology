# IOF Supply Chain Demo: 20 competency queries

**Note:** your GraphDB repository **IOF-SC** already holds this
data. The old v1 demo data was removed and replaced. To use the queries, open
**SPARQL** in GraphDB, paste in a file from `queries/`, and click Run.

## Setting up GraphDB (first time)

You need GraphDB Desktop (free edition) installed. Open it, and the Workbench opens in your browser at http://localhost:7200.

### 1. Create a repository with reasoning on
- Go to **Setup → Repositories → Create new repository → GraphDB Repository**.
- **Repository ID:** `IOF-SC`
- **Ruleset:** `OWL2-RL (Optimized)`. This is the setting that turns on reasoning. You can't change it later without recreating the repository.
- Leave the other settings as they are and click **Create**.
- Select **IOF-SC** from the repository menu in the top right.

### 2. Import the two files, once
- Go to **Import → Upload RDF files** and pick both files:
  - `1-iof-supplychain-ontology-202604.ttl`, the ontology
  - `2-supplychain-data-v2.ttl`, the data
- Tick both and click **Import**. Keep the target as the **default graph**.
- Wait for a green ✓ next to each. Uploading alone isn't enough. The files must show as imported.
- Import each file only once. Importing an old or duplicate file adds stale data and inflates the counts. To start over, delete the repository and repeat steps 1 and 2.

### 3. Run a query
- Open a file from `queries/` in a text editor. Each starts with a `# Qnn.` line that states the question in plain English.
- Go to **SPARQL**, click in the box, press **Cmd+A** (Ctrl+A on Windows), then **Delete** so it's empty.
- Paste the whole file and click **Run**. If the old text is left in, the PREFIX lines appear twice and you get a duplicate or malformed PREFIX error.

### 4. Turn on "Include inferred data"
- It's the `>>` toggle above the results, and it must be highlighted.
- When it's off, almost every query returns nothing. Only Q02 and Q15 work without it. The data never says "Supplier" directly. The reasoner works it out from roles, and also adds the reverse links, such as `owns` from `ownedBy`.

### Quick check
Run Q01 and you should see 4 suppliers. If you get 0 rows, check that IOF-SC is selected, both files show ✓, and the `>>` toggle is on.

## What's in this folder

| File | What it is |
|---|---|
| `2-supplychain-data-v2.ttl` | the new dataset: 24 shipments, about 5,300 triples |
| `queries/Q01 … Q20.rq` | 20 queries. The first line of each is the question in plain English |
| `generate_data.py` | the script that builds the data (Python + rdflib) |
| `make_queries.py` | the script that writes the 20 query files |

The ontology file is the same as before: `../iof-graphdb-demo/1-iof-supplychain-ontology-202604.ttl`.

## The data, in one paragraph

Three suppliers (Acme Steel, Nordic Alloys and Delta Plastics) ship steel coil,
aluminium sheet and polymer pellets to two buyers (Beta Motors and Gamma
Appliances) under 10 purchase orders. FastFreight Logistics moves the goods by
road with three trucks, and OceanLink Shipping moves Nordic's goods by sea. Each
lot is weighed at the ship-from plant and weighed again in the receiving
appraisal at the ship-to dock. 22 of the 24 shipments have an ASN, and a few lots
lose weight in transit.

## Key individuals (IRIs you can use in your own queries)

All data individuals use the prefix `ex: <http://example.org/sc/>`.

| Thing | IRI |
|---|---|
| Suppliers | `ex:acmeSteel`, `ex:nordicAlloys`, `ex:deltaPlastics` |
| Buyers | `ex:betaMotors`, `ex:gammaAppliances` |
| Carriers | `ex:fastFreight` (road), `ex:oceanLink` (sea) |
| Vehicles | `ex:truck1`, `ex:truck2`, `ex:truck3`, `ex:vessel1` (MV Nordic Star) |
| Ship-from sites | `ex:site_pittsburgh`, `ex:site_oslo`, `ex:site_houston` |
| Ship-to sites | `ex:site_detroit`, `ex:site_louisville` |
| Product classifiers | `ex:product_steelCoil`, `ex:product_aluminiumSheet`, `ex:product_polymerPellets` |
| NAICS classifiers | `ex:naics_331110`, `ex:naics_331`, `ex:naics_31_33`, … |
| Unit | `unit:KiloGM` = `<http://qudt.org/vocab/unit/KiloGM>` |
| Per shipment *n* (1 to 24) | `ex:lot`*n*, `ex:lot`*n*`_weight`, `ex:shipment`*n*, `ex:shipmentPrep`*n*, `ex:transport`*n*, `ex:departure`*n*, `ex:arrival`*n*, `ex:asn`*n*, `ex:receiving`*n*, `ex:weighing`*n*, `ex:appraisal`*n*, `ex:goodsReceipt`*n* |
| Per order *k* (1 to 10) | `ex:po`*k*, `ex:supplyRel`*k* |

For example, to see everything about Acme Steel: `DESCRIBE <http://example.org/sc/acmeSteel>`.

## How each requirement is modelled (only IOF/BFO properties)

**Weight is a quality of the material entity**
```
lot --hasQuality--> lot_weight (ex:Weight, subclass of bfo:quality)
weighing (MeasurementProcess, occursAt ship-from site) --hasOutput--> record
record (MeasurementInformationContentEntity) --isAbout--> lot
                                             --describes--> lot_weight
                                             --has continuant part at all times--> value
value (MeasuredValueExpression) --isMeasuredValueOfAtSomeTime--> lot_weight
                                --hasSimpleExpressionValue--> 4500.0
                                --qudt:hasUnit--> unit:KiloGM   (QUDT unit, symbol "kg")
```
At the ship-to dock, the same pattern is used inside an `AppraisalProcess`, which is part of the `LogisticsReceivingProcess` and outputs a `GoodsReceipt`.

**NAICS (6-digit) as classifiers**
```
naics_331110 (NAICSClassifier) --classifies--> Acme Steel
             --prescribedBy--> iof:NAICS2022Scheme
             --designatedBy--> NAICSCodeIdentifier "331110"
             --specializes--> naics_331 --specializes--> naics_31_33
iof:NAICSNationalIndustryLevel --categorizes--> naics_331110
```
Codes: Acme Steel 331110, Nordic Alloys 331315, Delta Plastics 325211,
Beta Motors 336110, Gamma Appliances 335220, FastFreight 484121, OceanLink 483111.

**Advance shipment notice**
```
asn (AdvanceShipmentNotice) --isAbout--> shipment, supplier, buyer
                            --isOutputOf--> shipment preparation process
shipment preparation process --precedes--> arrival process (part of the transport)
```

**Ship-from / ship-to locations:** these are `GeospatialSite`s with a `ShipFromLocationRole` or `ShipToLocationRole`. Each one is the site (`occursAt`) of the shipment preparation process or the receiving process, and is designated by a `GlobalLocationNumber` prescribed by `iof-ind:GLNScheme`.

**Time:** a process `occupies temporal region` an interval. The interval `has first/last instant` instants, and each instant `hasValueExpressionAtAllTimes` a `TemporalInstantValueExpression` with `hasDateTimeInstantValue`.

**Unit of measure (kg) with QUDT.** The number and its unit sit on the same value expression. `iof:hasSimpleExpressionValue` holds the number, and `qudt:hasUnit` points to the QUDT unit individual `unit:KiloGM`, whose `qudt:symbol` is "kg". To get the unit symbol in a query, use `?value qudt:hasUnit/qudt:symbol ?unit` (as in Q07). Earlier versions used a "kilogram" `Classifier`; that has been removed.

**Product type as a Classifier (e.g. "steel coil").** In IOF, a `Classifier` is an information content entity that `classifies` things. It stands for a *kind* of thing, the way a UNSPSC commodity code does: every member of the set it designates is an instance of that kind. It is not an identifier for one particular lot.
```
ex:product_steelCoil (iof:Classifier, label "steel coil") --classifies--> ex:lot1, ex:lot2, …
ex:lot1 --designatedBy--> LotIdentifier "LOT-20260001"     (this is the ID of one specific lot)
```
So "which lots are steel coil?" is `ex:product_steelCoil iof:classifies ?lot`, and "what is this lot's ID?" goes through `designatedBy`/`hasTextValue`. NAICS codes work the same way for companies, and transport-mode classifiers (`iof-ind:RoadTransportMode`, `iof-ind:MaritimeTransportMode`) work the same way for transport processes.

**Ownership: `iof:owns` and its inverse `iof:ownedBy`.** `owns` goes from a person or business organization to the independent continuant it legally holds. `ownedBy` goes from the material entity to the owner. The ontology declares `ownedBy owl:inverseOf owns`, so you only need to state one direction and the reasoner adds the other.
```
asserted:  ex:lot1 --ownedBy--> ex:acmeSteel          inferred:  ex:acmeSteel --owns--> ex:lot1
asserted:  ex:acmeSteel --owns--> ex:shipment1        inferred:  ex:shipment1 --ownedBy--> ex:acmeSteel
```
With "Include inferred data" on, you can query in whichever direction you like.

**Departure and arrival times.** A time is not a literal on the transport itself. The transport process occupies a temporal region (an interval). The departure time is that interval's *first instant* and the arrival time is its *last instant*. Each instant has a value expression that holds the actual `xsd:dateTime`.
```
ex:transport1 (iof:TransportProcess)
   --bfo:occupies temporal region (BFO_0000199)--> ex:transport1_interval (bfo:one-dimensional temporal region, BFO_0000038)
       --bfo:has first instant (BFO_0000222)--> ex:transport1_start (bfo:temporal instant, BFO_0000203)
             --iof:hasValueExpressionAtAllTimes--> ex:transport1_start_value (iof:TemporalInstantValueExpression)
                   --iof:hasDateTimeInstantValue--> "2026-10-26T08:00:00"^^xsd:dateTime     ← departure
       --bfo:has last instant (BFO_0000224)--> ex:transport1_end
             --iof:hasValueExpressionAtAllTimes--> ex:transport1_end_value
                   --iof:hasDateTimeInstantValue--> "2026-10-31T12:00:00"^^xsd:dateTime     ← arrival
```
In SPARQL (with `PREFIX bfo: <http://purl.obolibrary.org/obo/>`, as in the query files):
```sparql
?tp bfo:BFO_0000199 ?iv .
?iv bfo:BFO_0000222/iof:hasValueExpressionAtAllTimes/iof:hasDateTimeInstantValue ?departed ;
    bfo:BFO_0000224/iof:hasValueExpressionAtAllTimes/iof:hasDateTimeInstantValue ?arrived .
```
The transport also has a `DepartureProcess` and an `ArrivalProcess` as occurrent parts (`ex:departure1`, `ex:arrival1`), which occur at the ship-from and ship-to sites. Every other process (shipment preparation, weighing, receiving) uses the same interval pattern for its times.

**Roles → inferred classes:** suppliers have supplier and consignor roles, so they're inferred as Supplier and Shipper. Buyers have customer, buyer, consignee and recipient roles, so they're inferred as Customer, Buyer and Consignee. Carriers have a transportation service provider role, so they're inferred as Carrier. Trucks and the vessel have transport equipment and means of transport roles, so they're inferred as PieceOfTransportEquipment.

## Things I had to decide

- **`ex:Weight`:** IOF 202604 has no weight or mass class, so I added one class, `ex:Weight ⊑ bfo:quality`. No new properties were added.
- **Unit:** IOF has no unit property, so the value expression uses QUDT: `qudt:hasUnit unit:KiloGM` (http://qudt.org/schema/qudt/hasUnit, http://qudt.org/vocab/unit/KiloGM). `qudt:hasUnit` is defined in the repo's `cache/QUDT/SCHEMA_QUDT-v2.1.rdf`; the QUDT unit vocabulary is not in the repo, so the data declares `unit:KiloGM` (type `qudt:Unit`, label "Kilogram", `qudt:symbol "kg"`). Q07 reads the symbol via `qudt:hasUnit/qudt:symbol`.
- **GLN numbers:** these are made up, but have the right length.
- **Ownership:** each lot is `ownedBy` its supplier and each shipment is owned by (`owns`) its supplier, as at dispatch. Transfer of ownership to the buyer over time isn't modelled.

## Things the reasoner revealed about IOF (worth knowing when you write queries)

- `classifies` has a chain axiom (`generalizes ∘ classifies`). Only the 6-digit code is asserted, but the subsector (331) and sector (31-33) classifiers also *classify* the company after reasoning. Q03 relies on this.
- `categorizes` has a chain axiom (`categorizes ∘ generalizes`). As a result, `NAICSSubSectorLevel` also categorizes every 6-digit code under it. Q04 filters on the code length because of this.
- The transport-mode individuals have a numeric `skos:altLabel` (e.g. "3.0"). Under OWL-RL it becomes an `rdfs:label` too, so the queries keep only the English label.

## The 20 questions (tested in your GraphDB with inference on)

| # | Question | Rows | Needs reasoning? |
|---|---|---|---|
| Q01 | Which organizations are suppliers? | 5 | yes |
| Q02 | 6-digit NAICS code and title of every company | 7 | no |
| Q03 | Companies in NAICS sector 31-33 (Manufacturing) | 5 | yes |
| Q04 | Companies per NAICS subsector, and their roles | 6 | yes |
| Q05 | Carriers, NAICS code, transport mode, shipments moved | 2 | yes |
| Q06 | Every shipment: lot ID, product, supplier, ship-from, ship-to | 24 | yes |
| Q07 | Dispatch weight of each lot and when it was weighed | 24 | yes |
| Q08 | Total dispatched weight per supplier and product | 3 | yes |
| Q09 | Total received weight per customer (receiving appraisal) | 2 | yes |
| Q10 | Lots that lost more than 1% of weight in transit | 3 | yes |
| Q11 | Transit days per shipment and mode | 24 | yes |
| Q12 | Late road shipments (more than 5 days) by supplier | 2 | yes |
| Q13 | ASNs: number, shipment, supplier, buyer, issue time | 22 | yes |
| Q14 | Shipments that arrived without an ASN | 2 | yes |
| Q15 | Average ASN lead time per supplier | 3 | no |
| Q16 | End-to-end trace of lot LOT-20260003 | 1 | yes |
| Q17 | Shipping lanes (ship-from GLN to ship-to GLN), shipments, kg | 6 | yes |
| Q18 | Supply network: supplier to buyer, POs, lots, kg | 6 | yes |
| Q19 | Trips per vehicle and carrier | 4 | yes |
| Q20 | Who delivered to the Beta Motors Detroit dock in October 2026 | 3 | yes |

"Needs reasoning" means the query returns nothing when GraphDB's
**Include inferred data** (`>>`) toggle is off.

## If you ever need to reload (for example, in a new repository)

1. In GraphDB, go to **Setup → Repositories → Create new repository → GraphDB Repository**. Set the ID to anything you like and the ruleset to **OWL2-RL (Optimized)**, then click Create.
2. Select that repository in the top right.
3. Go to **Import → Upload RDF files** and pick both
   `1-iof-supplychain-ontology-202604.ttl` and `2-supplychain-data-v2.ttl`.
4. **Tick both files and click Import.** Uploading alone doesn't load them. Wait for the green ✓. The data file takes about 5 minutes because GraphDB runs reasoning.
5. Go to **SPARQL**, check that the `>>` toggle is on, then paste a query and click Run.

To regenerate the data with a different size: `N_POS=20 python generate_data.py my-data.ttl`.


# Acknowledgements

This work made possible in part by NIIMBL and award 70NANB17H002 from the U.S Department of Commerce, National Institute of Standards and Technology (NIST).
