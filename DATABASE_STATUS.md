# Database audit
| Content | Included | Use |
|---|---:|---|
| v0.3 unified.xlsx | 3,485 Records rows plus original Experimental_features and Schema sheets | Source-preserved knowledge, catalogs and references; not all real measurements |
| AGH reduced-voltage startup | 43 raw .dat records | Four source-labelled conditions; feature extraction and training |
| UFFS generator | 3 user-supplied headerless CSV | Unlabelled electrical experiments, manual verified channel mapping |
| SQLite catalog | 3,896 unique rows on fresh seed | Common parameter-record format |
| Model features | 43 rows | Real raw-data derived, not synthetic examples |

Catalog includes 109 synchronous, 1,523 asynchronous and 2,264 unknown-family parameter records. Count refers to fields, **not 3,896 independently measured machines**. The 43 startup records come from four motor/condition groups rather than 43 physical machines.

The v0.3 workbook already includes material attributed to data_asynchrone.xlsx, asynchronous_motors.csv, ac_machine_diagnosis_database (2).xlsx and induction motor data.zip. The original workbook is carried through, not revalidated cell by cell. Raw startup recordings and generator files have been incorporated independently. No large online dataset was fetched. The provenance and license of every individual older workbook reference or converted catalog entry is not independently verified.

Missing: verified synchronous fault-labelled runs across independent machines; known sensor scale/headers for generator CSV and startup signals; matched nameplate and healthy/abnormal experiments for across-machine model validation; full saturation curves and identified circuits for reference prediction. Unknown values must remain unknown unless identifiable by stated equations and measured inputs.
