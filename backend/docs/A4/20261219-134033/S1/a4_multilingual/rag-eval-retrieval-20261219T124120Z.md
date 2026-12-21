# Évaluation RAG SmartCampus (retrieval)

- Date : 20261219T124120Z
- Questions : 46 · erreurs : 0
- Modèle d'embeddings : nomic-embed-text-v2-moe · top_k : 5 · seuil : 0.25

## Résultats globaux

| Métrique | Valeur | Cible |
| --- | --- | --- |
| Hit@k (document attendu retrouvé) | 97 % | ≥ 90 % |
| Rappel@5 (sources attendues) | 96 % | — |
| MRR (rang du bon document) | 0.827 | ≥ 0.8 |
| Précision@k (sources pertinentes) | 46 % | ≥ 50 % |
| Sources renvoyées sur questions hors base (moyenne) | 4.222 | proche de 0 |

## Par catégorie

| Catégorie | Questions | Hit@k | MRR | Couverture | Correct |
| --- | --- | --- | --- | --- | --- |
| formations | 10 | 100 % | 0.758 | — | — |
| prerequis | 9 | 100 % | 0.856 | — | — |
| admission | 9 | 100 % | 0.944 | — | — |
| tarifs | 9 | 89 % | 0.759 | — | — |
| hors_base | 9 | — | — | — | — |

## Détail par question

| ID | Hit | Rang | Sources | Faits manquants / problème |
| --- | --- | --- | --- | --- |
| FORM-01 | oui | 1 | iit-genie-informatique-brochure.md, iit-genie-informatique-curriculum.md, iit-genie-informatique-admission.md |  |
| FORM-02 | oui | 2 | iit-big-data-analyse-donnees-curriculum.md, iit-big-data-analyse-donnees-brochure.md, iit-big-data-analyse-donnees-admission.md |  |
| FORM-03 | oui | 1 | iit-cycle-preparatoire-curriculum.md, iit-cycle-preparatoire-brochure.md, iit-cycle-preparatoire-admission.md |  |
| FORM-04 | oui | 1 | iit-genie-civil-curriculum.md, iit-genie-civil-brochure.md |  |
| FORM-05 | oui | 2 | isb-master-of-business-administration-curriculum.md, isb-master-of-business-administration-admission.md, isb-master-of-business-administration-brochure.md, isb-bachelor-in-business-administration-curriculum.md |  |
| FORM-06 | oui | 1 | isb-national-license-in-management-brochure.md, isb-national-license-in-management-admission.md, isb-national-license-in-management-curriculum.md |  |
| FORM-07 | oui | 3 | iit-licence-reseaux-cybersecurite-curriculum.md, iit-licence-reseaux-cybersecurite-admission.md, iit-licence-reseaux-cybersecurite-brochure.md |  |
| FORM-08 | oui | 1 | iit-genie-informatique-curriculum.md |  |
| FORM-09 | oui | 1 | iit-mastere-industries-4-0-brochure.md, iit-mastere-industries-4-0-admission.md, iit-mecatronique-systemes-intelligents-brochure.md |  |
| FORM-10 | oui | 4 | isb-master-of-business-administration-admission.md, isb-master-of-business-administration-curriculum.md, isb-bachelor-in-business-administration-admission.md, isb-master-of-business-administration-brochure.md |  |
| PRE-01 | oui | 1 | iit-cycle-preparatoire-admission.md, iit-cycle-preparatoire-brochure.md, iit-cycle-preparatoire-curriculum.md |  |
| PRE-02 | oui | 1 | iit-big-data-analyse-donnees-admission.md, iit-big-data-analyse-donnees-curriculum.md, iit-big-data-analyse-donnees-brochure.md |  |
| PRE-03 | oui | 1 | iit-mecatronique-systemes-intelligents-admission.md, iit-mecatronique-systemes-intelligents-brochure.md, iit-mecatronique-systemes-intelligents-curriculum.md |  |
| PRE-04 | oui | 1 | iit-genie-informatique-admission.md, iit-genie-informatique-brochure.md, iit-genie-informatique-curriculum.md |  |
| PRE-05 | oui | 2 | iit-genie-des-procedes-brochure.md, iit-genie-des-procedes-admission.md, iit-genie-des-procedes-curriculum.md |  |
| PRE-06 | oui | 1 | iit-mastere-industries-4-0-admission.md, iit-mastere-industries-4-0-brochure.md, iit-mecatronique-systemes-intelligents-brochure.md, iit-genie-industriel-admission.md |  |
| PRE-07 | oui | 1 | isb-master-accounting-admission.md, isb-master-accounting-brochure.md, isb-master-accounting-curriculum.md, isb-master-of-business-administration-admission.md |  |
| PRE-08 | oui | 5 | isb-national-license-in-management-admission.md, isb-master-of-business-administration-curriculum.md, isb-national-license-in-management-curriculum.md, isb-master-of-business-administration-brochure.md, isb-master-of-business-administration-admission.md |  |
| PRE-09 | oui | 1 | isb-bachelor-in-business-administration-admission.md, isb-master-of-business-administration-admission.md, isb-bachelor-in-business-administration-curriculum.md, isb-bachelor-in-business-administration-brochure.md |  |
| ADM-01 | oui | 1 | isb-master-of-business-administration-admission.md, isb-master-of-business-administration-brochure.md, isb-master-of-business-administration-curriculum.md, isb-bachelor-in-business-administration-admission.md |  |
| ADM-02 | oui | 1 | isb-master-digital-marketing-admission.md, isb-master-digital-marketing-english-admission.md, isb-master-digital-marketing-brochure.md |  |
| ADM-03 | oui | 1 | isb-master-of-business-administration-admission.md, isb-master-of-business-administration-brochure.md, isb-master-of-business-administration-curriculum.md |  |
| ADM-04 | oui | 1 | isb-national-license-in-private-law-admission.md, isb-national-license-in-private-law-brochure.md, isb-national-license-in-private-law-curriculum.md |  |
| ADM-05 | oui | 1 | isb-master-droit-des-affaires-admission.md, isb-master-droit-des-affaires-curriculum.md, isb-master-droit-des-affaires-brochure.md |  |
| ADM-06 | oui | 1 | iit-genie-mecanique-brochure.md, iit-genie-mecanique-admission.md, iit-genie-mecanique-curriculum.md |  |
| ADM-07 | oui | 1 | isb-bachelor-in-business-intelligence-admission.md, isb-bachelor-in-business-intelligence-curriculum.md, isb-bachelor-in-business-intelligence-brochure.md |  |
| ADM-08 | oui | 1 | isb-master-corporate-finance-financial-engineering-admission.md, isb-master-corporate-finance-financial-engineering-curriculum.md, isb-master-corporate-finance-financial-engineering-brochure.md |  |
| ADM-09 | oui | 2 | isb-national-license-in-management-brochure.md, isb-national-license-in-management-admission.md, isb-national-license-in-management-curriculum.md |  |
| TAR-01 | oui | 2 | iit-cycle-preparatoire-curriculum.md, iit-cycle-preparatoire-admission.md, iit-cycle-preparatoire-brochure.md, iit-mastere-industries-4-0-admission.md, iit-genie-industriel-admission.md |  |
| TAR-02 | oui | 3 | iit-genie-informatique-brochure.md, iit-genie-informatique-curriculum.md, iit-genie-informatique-admission.md |  |
| TAR-03 | oui | 1 | iit-systemes-embarques-iot-admission.md, iit-systemes-embarques-iot-curriculum.md, iit-systemes-embarques-iot-brochure.md |  |
| TAR-04 | oui | 1 | iit-frais-inscription-conditions-generales.md, isa-architecture-admission.md, iit-systemes-embarques-iot-admission.md |  |
| TAR-05 | oui | 1 | iit-systemes-embarques-iot-admission.md, iit-genie-logiciel-systemes-intelligents-admission.md, iit-mastere-industries-4-0-admission.md, iit-cycle-preparatoire-admission.md, iit-mecatronique-systemes-intelligents-admission.md |  |
| TAR-06 | NON | — | iit-genie-informatique-brochure.md, iit-genie-civil-curriculum.md, iit-genie-informatique-curriculum.md |  |
| TAR-07 | oui | 1 | iit-mecatronique-systemes-intelligents-admission.md, iit-genie-logiciel-systemes-intelligents-admission.md, iit-mecatronique-systemes-intelligents-brochure.md |  |
| TAR-08 | oui | 1 | iit-frais-inscription-conditions-generales.md, iit-mastere-industries-4-0-admission.md, isa-architecture-admission.md |  |
| TAR-09 | oui | 1 | isb-national-license-in-management-brochure.md, isb-national-license-in-private-law-brochure.md, isb-national-license-in-business-law-brochure.md, isb-licence-business-economics-brochure.md, isb-msc-in-finance-brochure.md |  |
| HORS-01 | hors base | — | iit-genie-informatique-brochure.md, iit-genie-informatique-admission.md, iit-genie-informatique-curriculum.md, iit-genie-logiciel-systemes-intelligents-admission.md, iit-genie-logiciel-systemes-intelligents-brochure.md |  |
| HORS-02 | hors base | — | isb-master-of-business-administration-curriculum.md, isb-master-of-business-administration-brochure.md, isb-master-of-business-administration-admission.md |  |
| HORS-03 | hors base | — | iit-cycle-preparatoire-brochure.md, iit-cycle-preparatoire-curriculum.md, iit-frais-inscription-conditions-generales.md, iit-mastere-industries-4-0-admission.md |  |
| HORS-04 | hors base | — | iit-cycle-preparatoire-admission.md, iit-genie-logiciel-systemes-intelligents-admission.md, iit-genie-industriel-admission.md, iit-systemes-embarques-iot-admission.md, iit-mastere-industries-4-0-admission.md |  |
| HORS-05 | hors base | — | iit-mastere-industries-4-0-admission.md, iit-mecatronique-systemes-intelligents-admission.md, iit-mastere-industries-4-0-brochure.md, iit-genie-logiciel-systemes-intelligents-admission.md, iit-big-data-analyse-donnees-admission.md |  |
| HORS-06 | hors base | — | iit-systemes-embarques-iot-curriculum.md, iit-mastere-industries-4-0-admission.md, iit-cycle-preparatoire-curriculum.md, iit-systemes-embarques-iot-admission.md, iit-seier-curriculum.md |  |
| HORS-07 | hors base | — | iit-genie-civil-admission.md, iit-genie-civil-brochure.md, iit-genie-civil-curriculum.md, iit-genie-industriel-admission.md |  |
| HORS-08 | hors base | — | iit-cycle-preparatoire-admission.md, iit-cycle-preparatoire-brochure.md, iit-systemes-embarques-iot-admission.md, iit-genie-logiciel-systemes-intelligents-admission.md |  |
| HORS-09 | hors base | — | isb-national-license-in-private-law-brochure.md, isb-national-license-in-private-law-admission.md, isb-national-license-in-private-law-curriculum.md |  |
