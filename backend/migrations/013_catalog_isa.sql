-- =====================================================================
-- 013 - Catalogue OFFICIEL de l'ISA (International School of Architecture, section de l'IIT)
--
-- GENERE par scripts/build_official_catalog.py 013 a partir de data/knowledge_base : ne pas
-- modifier a la main ; corriger le script ou les fiches puis regenerer (avant application uniquement).
--
-- * Diplome National d'Architecte (6 ans, DPCEA apres 2 ans) : presentation, debouches et
--   conditions d'admission publiees ;
-- * droits d'inscription 2026-2027 (800 TND / 800 EUR) ; frais de scolarite non publies : aucun
--   montant n'est invente ;
-- * pas de plan d'etudes : la fiche ne donne pas les matieres, seulement les annees.
-- L'etablissement est cree par la migration 011.
-- Pas de BEGIN/COMMIT : app.db.migrate execute ce fichier dans une transaction.
-- =====================================================================


-- ISA DNA-ARCH ------------------------------------------------------------------------
INSERT INTO program (institution_id, code, name, description, cycle, duration_years, degree, capacity,
                     teaching_languages, career_outcomes, is_active)
SELECT id, 'DNA-ARCH', 'Diplôme National d''Architecte',
       'Former des architectes selon un cursus aligné avec la charte UNESCO / UIA de la formation des architectes, permettant de maîtriser la conception architecturale et urbaine, les aspects techniques, environnementaux, juridiques et la gestion de projet. Premier cycle (2 ans — 1re et 2e années, 2 x 60 crédits) : Conduit au Diplôme du Premier Cycle d''Études en Architecture (DPCEA) — acquisition des bases d''une culture architecturale, des processus de conception et de la pratique du projet. Deuxième cycle (4 ans — 3e à 6e années, 4 x 60 crédits) : 3e et 4e années (2 x 60 crédits) : Maîtrise des problématiques propres à l''architecture et préparation aux modes d''exercice du métier (avec orientation en 4e année : Architecture Durable ou Architecture Générale). 5e année (60 crédits) : Un semestre d''étude et d''initiation à la recherche + un semestre de préparation du mémoire d''architecture (axes thématiques : Architecture Durable / Urbanisme Durable, Architecture à zéro émission / Architecture écologique, ou Architecture Thématique : Équipements universitaires, hospitaliers, civils..., Patrimoine, Architecture et ville). 6e année (60 crédits) : Stage professionnel constituant une mise en situation professionnelle de 8 mois minimum, encadrement, suivi, soutenance et jury menant au Diplôme National d''Architecte (DNA). Compétences génériques : CG1 (maîtrise de la méthodologie du projet architectural), CG2 (connaissances culturelles/artistiques, sciences humaines et sociales, sciences de l''environnement, sciences et techniques, méthodologie et gestion de projet), CG3 (aptitudes de communication). Compétences spécifiques (CS1 à CS16) : Conception architecturale et urbaine, maîtrise des échelles de conception, enjeux socio-économiques et écologiques, rôle social de l''architecte, histoire et théorie de l''architecture et de l''urbanisme, arts et métiers, sciences et technologies du bâtiment, représentation graphique, recherche scientifique, gestion de projet/chantier/aspects financiers, cadre juridique et déontologie.',
       'master', 6, 'Diplôme National d''Architecte (DNA) ; DPCEA à l''issue de la 2e année', NULL, '{}'::text[],
       'Avec le DPCEA (après 2 ans) : Emploi en agences d''architecture, d''urbanisme, d''architecture intérieure ou de design, bureaux d''études et d''ingénierie, entreprises BTP ou sociétés d''aménagement (missions préparatoires ou d''accompagnement de la conception). Avec le Diplôme National d''Architecte (DNA — après 6 ans) : M1 – Architecte en exercice libéral (maître d''œuvre en agence ou bureau d''études) ; M2 – Architecte Pilote de chantier (suivi, coordination, gestion administrative et financière en assistance à maîtrise d''ouvrage) ; M3 – Architecte de la fonction publique (collectivités locales et services de l''État : équipement, construction, planification urbaine) ; M4 – Architecte Entrepreneur BTP ; M5 – Architecte Promoteur Immobilier ; M6 – Architecte Conservateur du patrimoine (conservation, réhabilitation et restauration du bâti ancien et monuments historiques) ; M7 – Architecte Urbaniste (planification urbaine et aménagement du territoire) ; M8 – Architecte Designer (design intérieur et mobilier) ; M9 – Architecte chercheur de l''enseignement supérieur ; M10 – Architecte spécialiste en visualisation 3D (infographie, synthèse 3D, réalité virtuelle et augmentée) ; M11 – Architecte BIM Manager (Building Information Model) ; M12 – Architecte Expert auprès des tribunaux', true
FROM institution WHERE code = 'ISA'
ON CONFLICT (institution_id, code) DO UPDATE SET name = EXCLUDED.name, description = EXCLUDED.description,
  cycle = EXCLUDED.cycle, duration_years = EXCLUDED.duration_years, degree = EXCLUDED.degree,
  capacity = NULL, teaching_languages = EXCLUDED.teaching_languages,
  career_outcomes = EXCLUDED.career_outcomes, is_active = true;
UPDATE specialty SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISA' AND p.code = 'DNA-ARCH');
UPDATE admission_requirement SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISA' AND p.code = 'DNA-ARCH') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE tuition_fee SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISA' AND p.code = 'DNA-ARCH') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE payment_plan SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISA' AND p.code = 'DNA-ARCH') AND status <> 'archived' AND published_by_id IS NULL;
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISA' AND p.code = 'DNA-ARCH'), 'admission', 'prior_diploma', 'Baccalauréat ; les sections acceptées ne sont pas précisées par l''ISA.', NULL,
  NULL, NULL, true, 1, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISA' AND p.code = 'DNA-ARCH'), 'admission', 'document', 'Dossier à déposer au service scolarité : copie de la pièce d''identité (CIN ou passeport), copie du diplôme du baccalauréat, relevé de notes de l''année du bac, 3 enveloppes, 3 photos et le règlement intérieur signé (à demander au service scolarité).', NULL,
  NULL, NULL, true, 2, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISA' AND p.code = 'DNA-ARCH'), 'admission', 'other', 'Frais de scolarité non publiés : à demander au service scolarité de l''ISA.', NULL,
  NULL, NULL, false, 3, 'published', DATE '2026-09-01', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISA' AND p.code = 'DNA-ARCH'), '2026-2027', NULL, 'registration', 800, 'TND', 'Étudiants tunisiens, en supplément des frais de scolarité.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISA' AND p.code = 'DNA-ARCH'), '2026-2027', NULL, 'registration', 800, 'EUR', 'Étudiants internationaux, en supplément des frais de scolarité.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
UPDATE curriculum SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISA' AND p.code = 'DNA-ARCH') AND academic_year = '2026-2027';
