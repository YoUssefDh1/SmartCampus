-- =====================================================================
-- 007 - Catalogue OFFICIEL (remplace le catalogue de demonstration)
--
-- GENERE par scripts/build_official_catalog.py a partir de data/knowledge_base : ne pas modifier
-- a la main ; corriger le script ou les fiches puis regenerer (avant application uniquement).
--
-- * formations IIT et ISB, specialites/parcours, presentation et debouches ;
-- * conditions d'admission publiees (sans annee : valables tant qu'elles ne sont pas modifiees) ;
-- * frais IIT 2026-2027 (tarif national TND et international EUR, droits d'inscription 800) ;
--   l'ISB ne publie pas ses frais : aucun montant n'est invente ;
-- * plans d'etudes 2026-2027 quand la fiche donne le semestre de chaque matiere ;
-- * les lignes fictives (frais, conditions, paiements, specialites) sont archivees ou
--   desactivees, jamais supprimees : les preinscriptions existantes restent valides.
-- Pas de BEGIN/COMMIT : app.db.migrate execute ce fichier dans une transaction.
-- =====================================================================

INSERT INTO institution (code, name) VALUES
  ('IIT', 'Institut International de Technologie'),
  ('ISB', 'International School of Business')
ON CONFLICT (code) DO NOTHING;

-- Un tarif national (TND) et un tarif international (EUR) peuvent coexister.
DROP INDEX IF EXISTS tuition_fee_key;
CREATE UNIQUE INDEX tuition_fee_key ON tuition_fee
  (program_id, academic_year, fee_type, coalesce(study_year, 0), currency)
  WHERE status <> 'archived';

-- Brouillon de demonstration 2027-2028 (8 100 TND fictifs).
UPDATE tuition_fee SET status = 'archived'
 WHERE status = 'draft' AND published_by_id IS NULL AND description = 'Projet de tarif 2027-2028 (non publié)';


-- IIT PREPA-INT -----------------------------------------------------------------------
INSERT INTO program (institution_id, code, name, description, cycle, duration_years, degree, capacity,
                     teaching_languages, career_outcomes, is_active)
SELECT id, 'PREPA-INT', 'Cycle Préparatoire aux Grandes Écoles d''Ingénieurs (MP1 / MP2)',
       'Fournir aux étudiants une formation scientifique solide et un encadrement rigoureux assurés par des enseignants expérimentés, afin de préparer l''accès aux grandes écoles d''ingénieurs et au cycle ingénieur. Parcours préparatoire en 2 ans (MP1 et MP2) structuré autour des sciences fondamentales (Analyse, Algèbre, Physique, Chimie, Informatique, S.T.A) et des langues (Anglais, Français). Matières au programme : Note : Le groupe de modules GM 1 (probablement Physique 1) n''apparaît pas dans l''extrait source fourni et reste à vérifier sur le plan d''études comple, Physique 2, Analyse, Algèbre, Chimie, Informatique, S.T.A, Anglais, Français.',
       'preparatory', 2, 'Attestation de réussite du cycle préparatoire', NULL, ARRAY['fr', 'en']::text[],
       'Accès aux concours nationaux d''entrée aux grandes écoles d''ingénieurs et poursuite d''études en Cycle Ingénieur (à l''IIT ou dans d''autres écoles d''ingénieurs).', true
FROM institution WHERE code = 'IIT'
ON CONFLICT (institution_id, code) DO UPDATE SET name = EXCLUDED.name, description = EXCLUDED.description,
  cycle = EXCLUDED.cycle, duration_years = EXCLUDED.duration_years, degree = EXCLUDED.degree,
  capacity = NULL, teaching_languages = EXCLUDED.teaching_languages,
  career_outcomes = EXCLUDED.career_outcomes, is_active = true;
UPDATE specialty SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'PREPA-INT');
UPDATE admission_requirement SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'PREPA-INT') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE tuition_fee SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'PREPA-INT') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE payment_plan SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'PREPA-INT') AND status <> 'archived' AND published_by_id IS NULL;
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'PREPA-INT'), 'admission', 'bac_series', 'Baccalauréat scientifique : Mathématiques, Sciences expérimentales, Informatique ou Technique.', ARRAY['Mathématiques', 'Sciences expérimentales', 'Informatique', 'Technique']::text[],
  NULL, NULL, true, 1, 'published', DATE '2026-09-01', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'PREPA-INT'), '2026-2027', 1, 'tuition', 556, 'TND', 'Étudiants tunisiens. 1re année, à titre indicatif (« / 9 mois » selon la fiche officielle). Majoration annuelle de 5 % à partir de la 2e année. Pour un montant à jour, contacter l''IIT.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'PREPA-INT'), '2026-2027', 1, 'tuition', 234, 'EUR', 'Étudiants internationaux. 1re année, à titre indicatif (« / 9 mois » selon la fiche officielle). Majoration annuelle de 5 % à partir de la 2e année. Pour un montant à jour, contacter l''IIT.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'PREPA-INT'), '2026-2027', NULL, 'registration', 800, 'TND', 'Étudiants tunisiens, en supplément des frais de scolarité.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'PREPA-INT'), '2026-2027', NULL, 'registration', 800, 'EUR', 'Étudiants internationaux, en supplément des frais de scolarité.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
UPDATE curriculum SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'PREPA-INT') AND academic_year = '2026-2027';

-- IIT ING-INFO ------------------------------------------------------------------------
INSERT INTO program (institution_id, code, name, description, cycle, duration_years, degree, capacity,
                     teaching_languages, career_outcomes, is_active)
SELECT id, 'ING-INFO', 'Cycle Ingénieur en Génie Informatique',
       'Former des ingénieurs informaticiens dotés de compétences techniques, scientifiques et transversales avancées dans les domaines du génie logiciel, de l''informatique décisionnelle, de l''administration des réseaux, de la cybersécurité, de la science des données et de l''intelligence artificielle. 1re année (S1–S2) : Tronc commun (préparation DELF I et II incluse). 2e et 3e années (S3–S6) : Trois parcours de spécialisation (avec préparation IELTS 1, 2 et 3, stages et Projet de Fin d''Études en S6) : Génie Logiciel et Informatique Décisionnelle (GLID) ; Administration Réseau et de la Sécurité Informatique (ARSI) ; Science des Données et de l''Intelligence Artificielle (SDIA)',
       'engineering', 3, 'Diplôme National d''Ingénieur en Génie Informatique', NULL, ARRAY['fr', 'en']::text[],
       'Parcours GLID : Développeur logiciel, Architecte logiciel, Analyste en informatique décisionnelle, Analyste de données, Scientifique des données, Ingénieur en intelligence artificielle, Ingénieur Big Data, Ingénieur DevOps, Chef de projet informatique. Parcours ARSI : Administrateur systèmes et réseaux, Ingénieur réseaux, Ingénieur en cybersécurité, Ingénieur en sécurité des systèmes et des réseaux, Ingénieur Cloud, Ingénieur DevSecOps, Auditeur de la sécurité des systèmes d''information, Analyste SOC (centre des opérations de sécurité), Testeur d''intrusion / Hacker éthique. Parcours SDIA : Scientifique des données, Analyste de données, Ingénieur en apprentissage automatique, Ingénieur en intelligence artificielle, Ingénieur données, Ingénieur Big Data, Ingénieur en apprentissage profond, Ingénieur en vision par ordinateur, Ingénieur MLOps.', true
FROM institution WHERE code = 'IIT'
ON CONFLICT (institution_id, code) DO UPDATE SET name = EXCLUDED.name, description = EXCLUDED.description,
  cycle = EXCLUDED.cycle, duration_years = EXCLUDED.duration_years, degree = EXCLUDED.degree,
  capacity = NULL, teaching_languages = EXCLUDED.teaching_languages,
  career_outcomes = EXCLUDED.career_outcomes, is_active = true;
INSERT INTO specialty (program_id, name, description, is_active) VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-INFO'), 'Génie Logiciel et Informatique Décisionnelle (GLID)', NULL, true)
ON CONFLICT (program_id, name) DO UPDATE SET description = coalesce(EXCLUDED.description, specialty.description), is_active = true;
INSERT INTO specialty (program_id, name, description, is_active) VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-INFO'), 'Science de Données et Intelligence Artificielle (SDIA)', NULL, true)
ON CONFLICT (program_id, name) DO UPDATE SET description = coalesce(EXCLUDED.description, specialty.description), is_active = true;
INSERT INTO specialty (program_id, name, description, is_active) VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-INFO'), 'Administration Réseaux et Sécurité Informatique (ARSI)', NULL, true)
ON CONFLICT (program_id, name) DO UPDATE SET description = coalesce(EXCLUDED.description, specialty.description), is_active = true;
UPDATE specialty SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-INFO') AND name <> ALL(ARRAY['Génie Logiciel et Informatique Décisionnelle (GLID)', 'Science de Données et Intelligence Artificielle (SDIA)', 'Administration Réseaux et Sécurité Informatique (ARSI)']::text[]);
UPDATE admission_requirement SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-INFO') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE tuition_fee SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-INFO') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE payment_plan SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-INFO') AND status <> 'archived' AND published_by_id IS NULL;
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-INFO'), 'prerequisite', 'prior_diploma', 'Diplôme du cycle préparatoire (MP, PC ou PT).', NULL,
  (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'PREPA-INT'), NULL, false, 1, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-INFO'), 'prerequisite', 'prior_diploma', 'Ou une Licence dans une spécialité éligible : sciences et technologies de l''information, ingénierie des systèmes d''information, informatique de gestion, mathématiques (appliquées), réseaux, systèmes embarqués et IoT, multimédia et web, électronique et électrotechnique, intelligence d''affaires, mathématiques et informatique…', NULL,
  NULL, NULL, false, 2, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-INFO'), 'admission', 'other', 'Accès également possible avec un Mastère.', NULL,
  NULL, NULL, false, 3, 'published', DATE '2026-09-01', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-INFO'), '2026-2027', 1, 'tuition', 778, 'TND', 'Étudiants tunisiens. 1re année, à titre indicatif (« / 9 mois » selon la fiche officielle). Majoration annuelle de 5 % à partir de la 2e année. Pour un montant à jour, contacter l''IIT.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-INFO'), '2026-2027', 1, 'tuition', 234, 'EUR', 'Étudiants internationaux. 1re année, à titre indicatif (« / 9 mois » selon la fiche officielle). Majoration annuelle de 5 % à partir de la 2e année. Pour un montant à jour, contacter l''IIT.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-INFO'), '2026-2027', NULL, 'registration', 800, 'TND', 'Étudiants tunisiens, en supplément des frais de scolarité.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-INFO'), '2026-2027', NULL, 'registration', 800, 'EUR', 'Étudiants internationaux, en supplément des frais de scolarité.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
UPDATE curriculum SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-INFO') AND academic_year = '2026-2027';
INSERT INTO subject (code, name) VALUES ('ING-INFO-001', 'Mathématiques pour l''ingénieur') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-002', 'Probabilité et Statistiques') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-003', 'Système d''Exploitation') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-004', 'Transmission de données') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-005', 'Algorithmique et programmation procédurale en langage C') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-006', 'Programmation Python') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-007', 'Programmation Web 1') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-008', 'Bases de données') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-009', 'Architectures des Ordinateurs') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-010', 'Systèmes Logiques') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-011', 'Préparation à la certification DELF I') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-012', 'CE et management des entreprises') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-013', 'Comptabilité pour l''ingénieur') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-014', 'Méthodologie de recherche') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-015', 'Analyse numérique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-016', 'Recherche Opérationnelle et Aide à la Décision') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-017', 'Algorithmique II et Complexité des algorithmes') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-018', 'Intelligence Artificielle') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-019', 'Techniques multimédia') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-020', 'Programmation Web 2') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-021', 'Programmation Orientée Objets') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-022', 'Méthodologie d''analyse et de conception des logiciels') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-023', 'Théorie des Langages et Compilation') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-024', 'Architecture et protocoles réseaux (CCNA1)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-025', 'Administration des systèmes et réseaux sous Windows') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-026', 'Administration des systèmes et réseaux sous Linux (LPI 101)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-027', 'Préparation à la certification DELF II') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-028', 'Projet personnel et environnement juridique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-029', 'Ingénierie logicielle et cycle de vie des applications (SDLC)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-030', 'Qualité logicielle, validation et tests') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-031', 'Programmation concurrente et parallèle') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-032', 'Développement de systèmes communicants') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-033', 'Programmation web avancée') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-034', 'Programmation .NET') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-035', 'Architecture logicielle') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-036', 'Entrepôts de données (Data Warehouse)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-037', 'Administration des bases de données') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-038', 'Machine learning') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-039', 'Préparation à la certification IELTS 1') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-040', 'Analyse économique des projets innovants') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-041', 'Modélisation avancée des systèmes d''information') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-042', 'Applications d''entreprise : processus et intégration') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-043', 'Développement de systèmes distribués') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-044', 'Framework web') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-045', 'Programmation mobile') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-046', 'Cloud Computing') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-047', 'Systèmes d''information intégrés (ERP)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-048', 'Apprentissage profond (Deep Learning)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-049', 'Informatique décisionnelle (Business intelligence)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-050', 'Préparation à la certification IELTS 2') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-051', 'Travail en équipe et leadership de l''ingénieur') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-052', 'Accompagnement des startups et création d''entreprise') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-053', 'Projet de fin d''année') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-054', 'Préparation à l''environnement professionnel') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-055', 'Préparation à la certification IELTS 3') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-056', 'Gestion de projets') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-057', 'DevOps') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-058', 'Développement multiplateforme (Cross-Platform)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-059', 'Architecture logicielle avancée') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-060', 'Architecture de solutions d''entreprise agiles') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-061', 'Architecture orientée services (SOA)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-062', 'Big Data') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-063', 'Science des données (Data Science)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-064', 'Cloud computing 2') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-065', 'Internet des objets (IoT)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-066', 'Développement de systèmes embarqués') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-067', 'Systèmes automobiles embarqués') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-068', 'Clean Architecture') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-069', 'Fondamentaux de la cybersécurité') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-070', 'IA générative') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-071', 'Computer Vision') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-072', 'Premier stage') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-073', 'Deuxième stage') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-074', 'Projet de Fin d''étude (PFE)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-075', 'Statistique Inférentielle') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-076', 'Base de données NoSQL') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-077', 'Programmation avancée pour la data science') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-078', 'Deep Learning') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-079', 'Business intelligence') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-080', 'Gouvernance des données et DataOps') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-081', 'Time Series Analytics') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-082', 'NLP : Transformers, LLM & Rag') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-083', 'MLOps') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-084', 'Gestion avancée des données') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-085', 'Traitement et Framework Big Data') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-086', 'IA agentique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-087', 'Développement des systèmes embarqués') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-088', 'BlockChain') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-089', 'IA for Testing') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-090', 'ERP') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-091', 'Cryptographie') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-092', 'Administration des systèmes et des réseaux 2') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-093', 'Routage et commutation et réseau sans fil (CCNA2)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-094', 'Analyse de données (Data Analytics)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-095', 'Conception de réseaux et technologies WAN (CCNA3)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-096', 'Réseaux privés virtuels (VPN)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-097', 'Apprentissage profond pour la sécurité') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-098', 'Audit de la sécurité des systèmes d''information') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-099', 'Systèmes de détection d''intrusions (IDS)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-100', 'DevSecOps') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-101', 'Supervision des infrastructures réseaux : SOC & SIEM') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-102', 'Sécurité des infrastructures réseaux (CCNAS)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-103', 'Pentesting (Ethical Hacking)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-104', 'Cyber sécurité avancé') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-105', 'Qualité de service des réseaux (QoS)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-INFO-106', 'Projet de fin d''études (PFE)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO curriculum (program_id, specialty_id, academic_year, version, description, is_active)
SELECT (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-INFO'), NULL, '2026-2027',
  coalesce((SELECT max(version) FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-INFO')
            AND specialty_id IS NOT DISTINCT FROM NULL AND academic_year = '2026-2027'), 0) + 1,
  'Tronc commun — plan d''études officiel IIT (base de connaissances)', true;
INSERT INTO curriculum_subject (curriculum_id, subject_id, study_year, semester, credits, is_mandatory)
SELECT (SELECT id FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-INFO') AND specialty_id IS NOT DISTINCT FROM NULL AND academic_year = '2026-2027' AND is_active), s.id, v.y, v.sem, v.cr::smallint, v.mand FROM (VALUES
  ('ING-INFO-001', 1, 1, 2, true),
  ('ING-INFO-002', 1, 1, 2, true),
  ('ING-INFO-003', 1, 1, 3, true),
  ('ING-INFO-004', 1, 1, 2, true),
  ('ING-INFO-005', 1, 1, 3, true),
  ('ING-INFO-006', 1, 1, 3, true),
  ('ING-INFO-007', 1, 1, 2, true),
  ('ING-INFO-008', 1, 1, 3, true),
  ('ING-INFO-009', 1, 1, 2, true),
  ('ING-INFO-010', 1, 1, 2, true),
  ('ING-INFO-011', 1, 1, 3, true),
  ('ING-INFO-012', 1, 1, 1, true),
  ('ING-INFO-013', 1, 1, 1, true),
  ('ING-INFO-014', 1, 1, 1, true),
  ('ING-INFO-015', 1, 2, 1, true),
  ('ING-INFO-016', 1, 2, 2, true),
  ('ING-INFO-017', 1, 2, 3, true),
  ('ING-INFO-018', 1, 2, 3, true),
  ('ING-INFO-019', 1, 2, 1, true),
  ('ING-INFO-020', 1, 2, 2, true),
  ('ING-INFO-021', 1, 2, 3, true),
  ('ING-INFO-022', 1, 2, 3, true),
  ('ING-INFO-023', 1, 2, 2, true),
  ('ING-INFO-024', 1, 2, 2, true),
  ('ING-INFO-025', 1, 2, 2, true),
  ('ING-INFO-026', 1, 2, 2, true),
  ('ING-INFO-027', 1, 2, 3, true),
  ('ING-INFO-028', 1, 2, 1, true)
) v(code, y, sem, cr, mand) JOIN subject s ON s.code = v.code;
INSERT INTO curriculum (program_id, specialty_id, academic_year, version, description, is_active)
SELECT (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-INFO'), (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-INFO') AND name = 'Génie Logiciel et Informatique Décisionnelle (GLID)'), '2026-2027',
  coalesce((SELECT max(version) FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-INFO')
            AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-INFO') AND name = 'Génie Logiciel et Informatique Décisionnelle (GLID)') AND academic_year = '2026-2027'), 0) + 1,
  'Parcours Génie Logiciel et Informatique Décisionnelle (GLID) — plan d''études officiel IIT (base de connaissances) ; s''ajoute au tronc commun de la formation', true;
INSERT INTO curriculum_subject (curriculum_id, subject_id, study_year, semester, credits, is_mandatory)
SELECT (SELECT id FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-INFO') AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-INFO') AND name = 'Génie Logiciel et Informatique Décisionnelle (GLID)') AND academic_year = '2026-2027' AND is_active), s.id, v.y, v.sem, v.cr::smallint, v.mand FROM (VALUES
  ('ING-INFO-029', 2, 3, 3, true),
  ('ING-INFO-030', 2, 3, 3, true),
  ('ING-INFO-031', 2, 3, 3, true),
  ('ING-INFO-032', 2, 3, 2, true),
  ('ING-INFO-033', 2, 3, 3, true),
  ('ING-INFO-034', 2, 3, 3, true),
  ('ING-INFO-035', 2, 3, 2, true),
  ('ING-INFO-036', 2, 3, 3, true),
  ('ING-INFO-037', 2, 3, 2, true),
  ('ING-INFO-038', 2, 3, 3, true),
  ('ING-INFO-039', 2, 3, 2, true),
  ('ING-INFO-040', 2, 3, 1, true),
  ('ING-INFO-041', 2, 4, 3, true),
  ('ING-INFO-042', 2, 4, 3, true),
  ('ING-INFO-043', 2, 4, 2, true),
  ('ING-INFO-044', 2, 4, 2, true),
  ('ING-INFO-045', 2, 4, 2, true),
  ('ING-INFO-046', 2, 4, 3, true),
  ('ING-INFO-047', 2, 4, 2, true),
  ('ING-INFO-048', 2, 4, 3, true),
  ('ING-INFO-049', 2, 4, 2, true),
  ('ING-INFO-050', 2, 4, 2, true),
  ('ING-INFO-051', 2, 4, 1, true),
  ('ING-INFO-052', 2, 4, 1, true),
  ('ING-INFO-053', 2, 4, 4, true),
  ('ING-INFO-054', 3, 5, 1, true),
  ('ING-INFO-055', 3, 5, 2, true),
  ('ING-INFO-056', 3, 5, 2, true),
  ('ING-INFO-057', 3, 5, 3, true),
  ('ING-INFO-058', 3, 5, 2, true),
  ('ING-INFO-059', 3, 5, 3, true),
  ('ING-INFO-060', 3, 5, 3, true),
  ('ING-INFO-061', 3, 5, 2, true),
  ('ING-INFO-062', 3, 5, 3, true),
  ('ING-INFO-063', 3, 5, 3, true),
  ('ING-INFO-064', 3, 5, 3, false),
  ('ING-INFO-065', 3, 5, 3, false),
  ('ING-INFO-066', 3, 5, 3, false),
  ('ING-INFO-067', 3, 5, 3, false),
  ('ING-INFO-068', 3, 5, 3, false),
  ('ING-INFO-069', 3, 5, 3, false),
  ('ING-INFO-070', 3, 5, 3, false),
  ('ING-INFO-071', 3, 5, 3, false),
  ('ING-INFO-072', 3, 6, 3, true),
  ('ING-INFO-073', 3, 6, 3, true),
  ('ING-INFO-074', 3, 6, 24, true)
) v(code, y, sem, cr, mand) JOIN subject s ON s.code = v.code;
INSERT INTO curriculum (program_id, specialty_id, academic_year, version, description, is_active)
SELECT (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-INFO'), (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-INFO') AND name = 'Science de Données et Intelligence Artificielle (SDIA)'), '2026-2027',
  coalesce((SELECT max(version) FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-INFO')
            AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-INFO') AND name = 'Science de Données et Intelligence Artificielle (SDIA)') AND academic_year = '2026-2027'), 0) + 1,
  'Parcours Science de Données et Intelligence Artificielle (SDIA) — plan d''études officiel IIT (base de connaissances) ; s''ajoute au tronc commun de la formation', true;
INSERT INTO curriculum_subject (curriculum_id, subject_id, study_year, semester, credits, is_mandatory)
SELECT (SELECT id FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-INFO') AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-INFO') AND name = 'Science de Données et Intelligence Artificielle (SDIA)') AND academic_year = '2026-2027' AND is_active), s.id, v.y, v.sem, v.cr::smallint, v.mand FROM (VALUES
  ('ING-INFO-038', 2, 3, 3, true),
  ('ING-INFO-075', 2, 3, 2, true),
  ('ING-INFO-031', 2, 3, 3, true),
  ('ING-INFO-032', 2, 3, 2, true),
  ('ING-INFO-033', 2, 3, 3, true),
  ('ING-INFO-076', 2, 3, 3, true),
  ('ING-INFO-036', 2, 3, 3, true),
  ('ING-INFO-035', 2, 3, 2, true),
  ('ING-INFO-077', 2, 3, 3, true),
  ('ING-INFO-078', 2, 3, 3, true),
  ('ING-INFO-039', 2, 3, 2, true),
  ('ING-INFO-040', 2, 3, 1, true),
  ('ING-INFO-079', 2, 4, 2, true),
  ('ING-INFO-080', 2, 4, 3, true),
  ('ING-INFO-043', 2, 4, 2, true),
  ('ING-INFO-044', 2, 4, 2, true),
  ('ING-INFO-045', 2, 4, 2, true),
  ('ING-INFO-046', 2, 4, 3, true),
  ('ING-INFO-062', 2, 4, 2, true),
  ('ING-INFO-081', 2, 4, 3, true),
  ('ING-INFO-082', 2, 4, 3, true),
  ('ING-INFO-050', 2, 4, 2, true),
  ('ING-INFO-051', 2, 4, 1, true),
  ('ING-INFO-052', 2, 4, 1, true),
  ('ING-INFO-053', 2, 4, 4, true),
  ('ING-INFO-054', 3, 5, 1, true),
  ('ING-INFO-055', 3, 5, 2, true),
  ('ING-INFO-056', 3, 5, 2, true),
  ('ING-INFO-083', 3, 5, 3, true),
  ('ING-INFO-058', 3, 5, 2, true),
  ('ING-INFO-059', 3, 5, 3, true),
  ('ING-INFO-084', 3, 5, 3, true),
  ('ING-INFO-085', 3, 5, 2, true),
  ('ING-INFO-071', 3, 5, 3, true),
  ('ING-INFO-086', 3, 5, 3, true),
  ('ING-INFO-064', 3, 5, 3, false),
  ('ING-INFO-065', 3, 5, 3, false),
  ('ING-INFO-087', 3, 5, 3, false),
  ('ING-INFO-067', 3, 5, 3, false),
  ('ING-INFO-088', 3, 5, 3, false),
  ('ING-INFO-069', 3, 5, 3, false),
  ('ING-INFO-089', 3, 5, 3, false),
  ('ING-INFO-090', 3, 5, 3, false),
  ('ING-INFO-072', 3, 6, 3, true),
  ('ING-INFO-073', 3, 6, 3, true),
  ('ING-INFO-074', 3, 6, 24, true)
) v(code, y, sem, cr, mand) JOIN subject s ON s.code = v.code;
INSERT INTO curriculum (program_id, specialty_id, academic_year, version, description, is_active)
SELECT (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-INFO'), (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-INFO') AND name = 'Administration Réseaux et Sécurité Informatique (ARSI)'), '2026-2027',
  coalesce((SELECT max(version) FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-INFO')
            AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-INFO') AND name = 'Administration Réseaux et Sécurité Informatique (ARSI)') AND academic_year = '2026-2027'), 0) + 1,
  'Parcours Administration Réseaux et Sécurité Informatique (ARSI) — plan d''études officiel IIT (base de connaissances) ; s''ajoute au tronc commun de la formation', true;
INSERT INTO curriculum_subject (curriculum_id, subject_id, study_year, semester, credits, is_mandatory)
SELECT (SELECT id FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-INFO') AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-INFO') AND name = 'Administration Réseaux et Sécurité Informatique (ARSI)') AND academic_year = '2026-2027' AND is_active), s.id, v.y, v.sem, v.cr::smallint, v.mand FROM (VALUES
  ('ING-INFO-069', 2, 3, 3, true),
  ('ING-INFO-091', 2, 3, 3, true),
  ('ING-INFO-031', 2, 3, 3, true),
  ('ING-INFO-032', 2, 3, 2, true),
  ('ING-INFO-033', 2, 3, 3, true),
  ('ING-INFO-092', 2, 3, 3, true),
  ('ING-INFO-035', 2, 3, 2, true),
  ('ING-INFO-093', 2, 3, 3, true),
  ('ING-INFO-094', 2, 3, 2, true),
  ('ING-INFO-038', 2, 3, 3, true),
  ('ING-INFO-039', 2, 3, 2, true),
  ('ING-INFO-040', 2, 3, 1, true),
  ('ING-INFO-095', 2, 4, 3, true),
  ('ING-INFO-096', 2, 4, 3, true),
  ('ING-INFO-043', 2, 4, 2, true),
  ('ING-INFO-044', 2, 4, 2, true),
  ('ING-INFO-045', 2, 4, 2, true),
  ('ING-INFO-046', 2, 4, 3, true),
  ('ING-INFO-097', 2, 4, 2, true),
  ('ING-INFO-098', 2, 4, 3, true),
  ('ING-INFO-099', 2, 4, 2, true),
  ('ING-INFO-050', 2, 4, 2, true),
  ('ING-INFO-051', 2, 4, 1, true),
  ('ING-INFO-052', 2, 4, 1, true),
  ('ING-INFO-053', 2, 4, 4, true),
  ('ING-INFO-054', 3, 5, 1, true),
  ('ING-INFO-055', 3, 5, 2, true),
  ('ING-INFO-056', 3, 5, 2, true),
  ('ING-INFO-100', 3, 5, 3, true),
  ('ING-INFO-058', 3, 5, 2, true),
  ('ING-INFO-059', 3, 5, 3, true),
  ('ING-INFO-101', 3, 5, 3, true),
  ('ING-INFO-102', 3, 5, 2, true),
  ('ING-INFO-103', 3, 5, 3, true),
  ('ING-INFO-104', 3, 5, 3, true),
  ('ING-INFO-064', 3, 5, 3, false),
  ('ING-INFO-065', 3, 5, 3, false),
  ('ING-INFO-087', 3, 5, 3, false),
  ('ING-INFO-067', 3, 5, 3, false),
  ('ING-INFO-088', 3, 5, 3, false),
  ('ING-INFO-105', 3, 5, 3, false),
  ('ING-INFO-070', 3, 5, 3, false),
  ('ING-INFO-062', 3, 5, 3, false),
  ('ING-INFO-072', 3, 6, 3, true),
  ('ING-INFO-073', 3, 6, 3, true),
  ('ING-INFO-106', 3, 6, 24, true)
) v(code, y, sem, cr, mand) JOIN subject s ON s.code = v.code;

-- IIT ING-GC --------------------------------------------------------------------------
INSERT INTO program (institution_id, code, name, description, cycle, duration_years, degree, capacity,
                     teaching_languages, career_outcomes, is_active)
SELECT id, 'ING-GC', 'Cycle Ingénieur en Génie Civil',
       'Former des ingénieurs en Génie Civil capables de mobiliser des ressources humaines, des moyens techniques et des capitaux financiers dans la réalisation de projets d''infrastructure et de construction à l''échelle nationale et internationale. 3 ans (6 semestres : 2 années de tronc commun S1–S4 et 1 année de spécialisation S5–S6 avec trois parcours optionnels au choix en 3e année : Bâtiments, Ponts et chaussées, ou Ouvrages Maritimes).',
       'engineering', 3, 'Diplôme National d''Ingénieur en Génie Civil', NULL, ARRAY['fr']::text[],
       'Gestion de la construction et de projets (supervision de chantiers, coordination, contrôle qualité, délais et budgets). Génie des structures (conception, analyse et stabilité des bâtiments, ponts, barrages et fondations). Génie de l''environnement (traitement des eaux, gestion des déchets, contrôle de la pollution, restauration des écosystèmes). Urbanisme et développement des infrastructures (planification urbaine, réseaux de transport et équipements publics). Génie des transports (routes, autoroutes, voies ferrées, aéroports). Hydraulique et ressources en eau (barrages, canaux, réseaux d''eau, contrôle des crues, traitement des eaux usées). Génie géotechnique (comportement des sols, fondations, stabilité des sols). Bureaux d''études et de conseil (études de faisabilité, conception, conformité technique, réglementaire et environnementale). Secteur public et administration (planification, politiques publiques, suivi budgétaire et contrôle des travaux publics). Recherche et développement (nouveaux matériaux, techniques innovantes et pratiques durables).', true
FROM institution WHERE code = 'IIT'
ON CONFLICT (institution_id, code) DO UPDATE SET name = EXCLUDED.name, description = EXCLUDED.description,
  cycle = EXCLUDED.cycle, duration_years = EXCLUDED.duration_years, degree = EXCLUDED.degree,
  capacity = NULL, teaching_languages = EXCLUDED.teaching_languages,
  career_outcomes = EXCLUDED.career_outcomes, is_active = true;
INSERT INTO specialty (program_id, name, description, is_active) VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GC'), 'Bâtiments', NULL, true)
ON CONFLICT (program_id, name) DO UPDATE SET description = coalesce(EXCLUDED.description, specialty.description), is_active = true;
INSERT INTO specialty (program_id, name, description, is_active) VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GC'), 'Ponts et chaussées', NULL, true)
ON CONFLICT (program_id, name) DO UPDATE SET description = coalesce(EXCLUDED.description, specialty.description), is_active = true;
INSERT INTO specialty (program_id, name, description, is_active) VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GC'), 'Ouvrages maritimes', NULL, true)
ON CONFLICT (program_id, name) DO UPDATE SET description = coalesce(EXCLUDED.description, specialty.description), is_active = true;
UPDATE specialty SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GC') AND name <> ALL(ARRAY['Bâtiments', 'Ponts et chaussées', 'Ouvrages maritimes']::text[]);
UPDATE admission_requirement SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GC') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE tuition_fee SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GC') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE payment_plan SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GC') AND status <> 'archived' AND published_by_id IS NULL;
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GC'), 'prerequisite', 'prior_diploma', 'Diplôme du cycle préparatoire (MP, PC ou PT).', NULL,
  (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'PREPA-INT'), NULL, false, 1, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GC'), 'prerequisite', 'prior_diploma', 'Ou une Licence dans une spécialité éligible : maintenance industrielle, gestion ou logistique des systèmes industriels, mathématiques (appliquées), physique, physique et chimie, qualité, recherche opérationnelle, mathématiques et informatique, plasturgie, conception et fabrication mécaniques, mécanique et informatique industrielle, énergie et environnement…', NULL,
  NULL, NULL, false, 2, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GC'), 'admission', 'other', 'Accès également possible avec un Mastère.', NULL,
  NULL, NULL, false, 3, 'published', DATE '2026-09-01', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GC'), '2026-2027', 1, 'tuition', 556, 'TND', 'Étudiants tunisiens. 1re année, à titre indicatif (« / 9 mois » selon la fiche officielle). Majoration annuelle de 5 % à partir de la 2e année. Pour un montant à jour, contacter l''IIT.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GC'), '2026-2027', 1, 'tuition', 234, 'EUR', 'Étudiants internationaux. 1re année, à titre indicatif (« / 9 mois » selon la fiche officielle). Majoration annuelle de 5 % à partir de la 2e année. Pour un montant à jour, contacter l''IIT.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GC'), '2026-2027', NULL, 'registration', 800, 'TND', 'Étudiants tunisiens, en supplément des frais de scolarité.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GC'), '2026-2027', NULL, 'registration', 800, 'EUR', 'Étudiants internationaux, en supplément des frais de scolarité.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
UPDATE curriculum SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GC') AND academic_year = '2026-2027';
INSERT INTO subject (code, name) VALUES ('ING-GC-001', 'Préparation à la certification DELF I') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-002', 'Culture entrepreneuriale et gestion d''entreprise') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-003', 'Recherche scientifique et méthodologie de rédaction') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-004', 'Mathématiques pour l''ingénierie I') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-005', 'Mécanique générale') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-006', 'Informatique : langage de programmation (Python + Excel)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-007', 'Dessin assisté par ordinateur (DAO)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-008', 'Résistance des matériaux') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-009', 'Matériaux de construction et technologie du béton') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-010', 'Géologie de l''ingénieur') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-011', 'Électricité des bâtiments et énergies renouvelables') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-012', 'Microcontrôleur et systèmes connectés') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-013', 'Développement urbain durable et ingénierie environnementale') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-014', 'Topographie, levé et implantation') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-015', 'Préparation à la certification DELF II') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-016', 'Projet personnel et environnement juridique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-017', 'Mathématiques pour l''ingénierie II') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-018', 'Analyse numérique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-019', 'Mécanique des fluides et hydraulique urbaine') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-020', 'Mécanique des milieux continus') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-021', 'Introduction au Building Information Modeling (BIM) I') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-022', 'Calcul des structures I') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-023', 'Béton armé I') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-024', 'Mécanique des sols I') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-025', 'Procédures générales de construction') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-026', 'Système d''information géographique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-027', 'Préparation à la certification IELTS I') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-028', 'Analyse économique des projets innovants') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-029', 'Calcul des structures II') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-030', 'Béton armé II') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-031', 'Charpente métallique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-032', 'Calcul assisté par ordinateur (CAO)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-033', 'Introduction IA') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-034', 'Plaques et coques') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-035', 'Hydrologie et ouvrages hydrauliques') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-036', 'Routes, carrefours et échangeurs') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-037', 'Organisation de chantier') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-038', 'Thermique et acoustique des bâtiments') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-039', 'Mécanique des sols II') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-040', 'Préparation à la certification IELTS II') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-041', 'Accompagnement des startups et création d''entreprise') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-042', 'Projet de fin d''année PFA') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-043', 'Béton précontraint') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-044', 'Conception et calcul des ossatures de Bâtiments') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-045', 'Conception et calcul des ouvrages d''arts') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-046', 'Building Information Modeling BIM II') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-047', 'Dynamique des structures') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-048', 'Méthodes des éléments finis pour la conception structurelle') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-049', 'Routes et réseaux divers') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-050', 'Marchés, métré et planification') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-051', 'Introduction au génie côtier et maritime') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-052', 'Pathologies, diagnostic et réhabilitation des ouvrages') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-053', 'Préparation à la certification IELTS III') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-054', 'Préparation à la carrière et développement personnel') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-055', 'Options au choix : Rhéologie des nouveaux matériaux / Éléments finis avancés / Mécanique de la rupture / Construction en membranes / Construction avan') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-056', 'Dynamique des structures appliquées au génie parasismique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-057', 'Constructions mixtes') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-058', 'Modélisation des informations du bâtiment (BIM) III') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-059', 'Mini-projet 1 : Structures métalliques') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-060', 'Management de la qualité et sécurité sur chantier') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-061', 'Sécurité incendie et protection') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-062', 'Mini-projet 2 : Gestion de projets en génie civil (Supply chain)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-063', 'Mini-projet 3 : Bâtiment en béton armé (GM3-4 Eco-Smart Building)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-064', 'Mini-projet 4 : Bâtiment intelligent (GM3-4 Eco-Smart Building)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-065', 'Plomberie, climatisation et chauffage (GM3-4 Eco-Smart Building)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-066', 'Mini-projet 4 : Efficacité énergétique et conception écologique (GM3-4 Eco-Smart Building)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-067', 'Mini-projet 3 : Ponts mixtes (GM3-4 Ponts et Chaussées)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-068', 'Mini-projet 4 : Conception et construction routière (GM3-4 Ponts et Chaussées)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-069', 'Infrastructures ferroviaires (GM3-4 Ponts et Chaussées)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-070', 'Mini-projet 5 : Étude et conception des dalots (GM3-4 Ponts et Chaussées)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-071', 'Mini-projet 3 : Conception et étude des structures portuaires (GM3-4 Ouvrages maritimes)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-072', 'Mini-projet 4 : Étude des ouvrages maritimes (GM3-4 Ouvrages maritimes)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-073', 'Procédures générales de construction appliquées au génie maritime (GM3-4 Ouvrages maritimes)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-074', 'Mini-projet 5 : Usine de dessalement et réservoir (GM3-4 Ouvrages maritimes)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-075', 'Stage d''initiation (GM3-5 Stages)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-076', 'Stage de perfectionnement (GM3-5 Stages)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GC-077', 'Projet de fin d''études (GM3-5 Stages)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO curriculum (program_id, specialty_id, academic_year, version, description, is_active)
SELECT (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GC'), NULL, '2026-2027',
  coalesce((SELECT max(version) FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GC')
            AND specialty_id IS NOT DISTINCT FROM NULL AND academic_year = '2026-2027'), 0) + 1,
  'Tronc commun — plan d''études officiel IIT (base de connaissances)', true;
INSERT INTO curriculum_subject (curriculum_id, subject_id, study_year, semester, credits, is_mandatory)
SELECT (SELECT id FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GC') AND specialty_id IS NOT DISTINCT FROM NULL AND academic_year = '2026-2027' AND is_active), s.id, v.y, v.sem, v.cr::smallint, v.mand FROM (VALUES
  ('ING-GC-001', 1, 1, NULL, true),
  ('ING-GC-002', 1, 1, NULL, true),
  ('ING-GC-003', 1, 1, NULL, true),
  ('ING-GC-004', 1, 1, NULL, true),
  ('ING-GC-005', 1, 1, NULL, true),
  ('ING-GC-006', 1, 1, NULL, true),
  ('ING-GC-007', 1, 1, NULL, true),
  ('ING-GC-008', 1, 1, NULL, true),
  ('ING-GC-009', 1, 1, NULL, true),
  ('ING-GC-010', 1, 1, NULL, true),
  ('ING-GC-011', 1, 1, NULL, true),
  ('ING-GC-012', 1, 1, NULL, true),
  ('ING-GC-013', 1, 1, NULL, true),
  ('ING-GC-014', 1, 1, NULL, true),
  ('ING-GC-015', 1, 2, NULL, true),
  ('ING-GC-016', 1, 2, NULL, true),
  ('ING-GC-017', 1, 2, NULL, true),
  ('ING-GC-018', 1, 2, NULL, true),
  ('ING-GC-019', 1, 2, NULL, true),
  ('ING-GC-020', 1, 2, NULL, true),
  ('ING-GC-021', 1, 2, NULL, true),
  ('ING-GC-022', 1, 2, NULL, true),
  ('ING-GC-023', 1, 2, NULL, true),
  ('ING-GC-024', 1, 2, NULL, true),
  ('ING-GC-025', 1, 2, NULL, true),
  ('ING-GC-026', 1, 2, NULL, true),
  ('ING-GC-027', 2, 3, NULL, true),
  ('ING-GC-028', 2, 3, NULL, true),
  ('ING-GC-029', 2, 3, NULL, true),
  ('ING-GC-030', 2, 3, NULL, true),
  ('ING-GC-031', 2, 3, NULL, true),
  ('ING-GC-032', 2, 3, NULL, true),
  ('ING-GC-033', 2, 3, NULL, true),
  ('ING-GC-034', 2, 3, NULL, true),
  ('ING-GC-035', 2, 3, NULL, true),
  ('ING-GC-036', 2, 3, NULL, true),
  ('ING-GC-037', 2, 3, NULL, true),
  ('ING-GC-038', 2, 3, NULL, true),
  ('ING-GC-039', 2, 3, NULL, true),
  ('ING-GC-040', 2, 4, NULL, true),
  ('ING-GC-041', 2, 4, NULL, true),
  ('ING-GC-042', 2, 4, NULL, true),
  ('ING-GC-043', 2, 4, NULL, true),
  ('ING-GC-044', 2, 4, NULL, true),
  ('ING-GC-045', 2, 4, NULL, true),
  ('ING-GC-046', 2, 4, NULL, true),
  ('ING-GC-047', 2, 4, NULL, true),
  ('ING-GC-048', 2, 4, NULL, true),
  ('ING-GC-049', 2, 4, NULL, true),
  ('ING-GC-050', 2, 4, NULL, true),
  ('ING-GC-051', 2, 4, NULL, true),
  ('ING-GC-052', 2, 4, NULL, true),
  ('ING-GC-053', 3, 5, NULL, true),
  ('ING-GC-054', 3, 5, NULL, true),
  ('ING-GC-055', 3, 5, NULL, true),
  ('ING-GC-056', 3, 5, NULL, true),
  ('ING-GC-057', 3, 5, NULL, true),
  ('ING-GC-058', 3, 5, NULL, true),
  ('ING-GC-059', 3, 5, NULL, true),
  ('ING-GC-060', 3, 5, NULL, true),
  ('ING-GC-061', 3, 5, NULL, true),
  ('ING-GC-062', 3, 5, NULL, true),
  ('ING-GC-075', 3, 6, NULL, true),
  ('ING-GC-076', 3, 6, NULL, true),
  ('ING-GC-077', 3, 6, NULL, true)
) v(code, y, sem, cr, mand) JOIN subject s ON s.code = v.code;
INSERT INTO curriculum (program_id, specialty_id, academic_year, version, description, is_active)
SELECT (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GC'), (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GC') AND name = 'Bâtiments'), '2026-2027',
  coalesce((SELECT max(version) FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GC')
            AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GC') AND name = 'Bâtiments') AND academic_year = '2026-2027'), 0) + 1,
  'Parcours Bâtiments — plan d''études officiel IIT (base de connaissances) ; s''ajoute au tronc commun de la formation', true;
INSERT INTO curriculum_subject (curriculum_id, subject_id, study_year, semester, credits, is_mandatory)
SELECT (SELECT id FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GC') AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GC') AND name = 'Bâtiments') AND academic_year = '2026-2027' AND is_active), s.id, v.y, v.sem, v.cr::smallint, v.mand FROM (VALUES
  ('ING-GC-063', 3, 5, NULL, true),
  ('ING-GC-064', 3, 5, NULL, true),
  ('ING-GC-065', 3, 5, NULL, true),
  ('ING-GC-066', 3, 5, NULL, true)
) v(code, y, sem, cr, mand) JOIN subject s ON s.code = v.code;
INSERT INTO curriculum (program_id, specialty_id, academic_year, version, description, is_active)
SELECT (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GC'), (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GC') AND name = 'Ponts et chaussées'), '2026-2027',
  coalesce((SELECT max(version) FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GC')
            AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GC') AND name = 'Ponts et chaussées') AND academic_year = '2026-2027'), 0) + 1,
  'Parcours Ponts et chaussées — plan d''études officiel IIT (base de connaissances) ; s''ajoute au tronc commun de la formation', true;
INSERT INTO curriculum_subject (curriculum_id, subject_id, study_year, semester, credits, is_mandatory)
SELECT (SELECT id FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GC') AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GC') AND name = 'Ponts et chaussées') AND academic_year = '2026-2027' AND is_active), s.id, v.y, v.sem, v.cr::smallint, v.mand FROM (VALUES
  ('ING-GC-067', 3, 5, NULL, true),
  ('ING-GC-068', 3, 5, NULL, true),
  ('ING-GC-069', 3, 5, NULL, true),
  ('ING-GC-070', 3, 5, NULL, true)
) v(code, y, sem, cr, mand) JOIN subject s ON s.code = v.code;
INSERT INTO curriculum (program_id, specialty_id, academic_year, version, description, is_active)
SELECT (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GC'), (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GC') AND name = 'Ouvrages maritimes'), '2026-2027',
  coalesce((SELECT max(version) FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GC')
            AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GC') AND name = 'Ouvrages maritimes') AND academic_year = '2026-2027'), 0) + 1,
  'Parcours Ouvrages maritimes — plan d''études officiel IIT (base de connaissances) ; s''ajoute au tronc commun de la formation', true;
INSERT INTO curriculum_subject (curriculum_id, subject_id, study_year, semester, credits, is_mandatory)
SELECT (SELECT id FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GC') AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GC') AND name = 'Ouvrages maritimes') AND academic_year = '2026-2027' AND is_active), s.id, v.y, v.sem, v.cr::smallint, v.mand FROM (VALUES
  ('ING-GC-071', 3, 5, NULL, true),
  ('ING-GC-072', 3, 5, NULL, true),
  ('ING-GC-073', 3, 5, NULL, true),
  ('ING-GC-074', 3, 5, NULL, true)
) v(code, y, sem, cr, mand) JOIN subject s ON s.code = v.code;

-- IIT ING-GP --------------------------------------------------------------------------
INSERT INTO program (institution_id, code, name, description, cycle, duration_years, degree, capacity,
                     teaching_languages, career_outcomes, is_active)
SELECT id, 'ING-GP', 'Cycle Ingénieur en Génie des Procédés',
       'Former des ingénieurs en Génie des Procédés capables de répondre aux grands enjeux actuels, notamment la gestion de l''énergie, la transformation optimale des matières premières ainsi que la limitation des risques environnementaux et de sécurité. 1re et 2e années (S1–S4) : Tronc commun (opérations unitaires, phénomènes de transfert, chimie industrielle, matériaux, simulation des procédés, préparations aux certifications DELF B2 et IELTS). 3e année (S5–S6) : Tronc commun + parcours optionnels en S5 (Énergétique, Environnement, Pétrole, Agroalimentaire) incluant des préparations aux certifications HSE, ISO 50001, ISO 14001, QHSE, HACCP et ISO 22000, suivis en S6 des stages et du Projet de Fin d''Études (PFE).',
       'engineering', 3, 'Diplôme National d''Ingénieur en Génie des Procédés', NULL, ARRAY['fr']::text[],
       'Chimie et pharmaceutique : Synthèse chimique contrôlée, chimie phytosanitaire, industrie pharmaceutique, fabrication de polymères, peintures et chimie des corps gras. Industrie électrique : Production d''électricité, services, maintenance et installation de systèmes électriques. Industrie alimentaire : Transformation des produits agricoles ou de la pêche en aliments industriels destinés principalement à la consommation humaine. Plastiques : Conception, fabrication et commercialisation de matériaux polymères (emballage, agriculture, transport, etc.). Industrie pétrolière : Chaînes industrielles du pétrole et du gaz, du gisement jusqu''à l''utilisateur final. Eau et assainissement : Infrastructures et services de fourniture d''eau potable et d''assainissement pour les ménages et les industries. Énergie : Services publics intégrés et production d''énergie (sources renouvelables et non renouvelables). Textiles : Conception, fabrication, commercialisation des textiles, étapes de transformation et utilités auxiliaires. Valorisation des déchets : Traitement et/ou valorisation des eaux, des déchets solides et gazeux.', true
FROM institution WHERE code = 'IIT'
ON CONFLICT (institution_id, code) DO UPDATE SET name = EXCLUDED.name, description = EXCLUDED.description,
  cycle = EXCLUDED.cycle, duration_years = EXCLUDED.duration_years, degree = EXCLUDED.degree,
  capacity = NULL, teaching_languages = EXCLUDED.teaching_languages,
  career_outcomes = EXCLUDED.career_outcomes, is_active = true;
INSERT INTO specialty (program_id, name, description, is_active) VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP'), 'Énergétique', NULL, true)
ON CONFLICT (program_id, name) DO UPDATE SET description = coalesce(EXCLUDED.description, specialty.description), is_active = true;
INSERT INTO specialty (program_id, name, description, is_active) VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP'), 'Environnement', NULL, true)
ON CONFLICT (program_id, name) DO UPDATE SET description = coalesce(EXCLUDED.description, specialty.description), is_active = true;
INSERT INTO specialty (program_id, name, description, is_active) VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP'), 'Pétrole', NULL, true)
ON CONFLICT (program_id, name) DO UPDATE SET description = coalesce(EXCLUDED.description, specialty.description), is_active = true;
INSERT INTO specialty (program_id, name, description, is_active) VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP'), 'Agroalimentaire', NULL, true)
ON CONFLICT (program_id, name) DO UPDATE SET description = coalesce(EXCLUDED.description, specialty.description), is_active = true;
UPDATE specialty SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP') AND name <> ALL(ARRAY['Énergétique', 'Environnement', 'Pétrole', 'Agroalimentaire']::text[]);
UPDATE admission_requirement SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE tuition_fee SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE payment_plan SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP') AND status <> 'archived' AND published_by_id IS NULL;
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP'), 'prerequisite', 'prior_diploma', 'Diplôme du cycle préparatoire (MP, PC ou PT).', NULL,
  (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'PREPA-INT'), NULL, false, 1, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP'), 'prerequisite', 'prior_diploma', 'Ou une Licence en génie des procédés industriels, génie chimique, procédés biotechnologiques, chimie industrielle, génie des procédés chimiques ou alimentaires.', NULL,
  NULL, NULL, false, 2, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP'), 'admission', 'other', 'Accès également possible avec un Mastère.', NULL,
  NULL, NULL, false, 3, 'published', DATE '2026-09-01', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP'), '2026-2027', 1, 'tuition', 611, 'TND', 'Étudiants tunisiens. 1re année, à titre indicatif (« / 9 mois » selon la fiche officielle). Majoration annuelle de 5 % à partir de la 2e année. Pour un montant à jour, contacter l''IIT.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP'), '2026-2027', 1, 'tuition', 234, 'EUR', 'Étudiants internationaux. 1re année, à titre indicatif (« / 9 mois » selon la fiche officielle). Majoration annuelle de 5 % à partir de la 2e année. Pour un montant à jour, contacter l''IIT.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP'), '2026-2027', NULL, 'registration', 800, 'TND', 'Étudiants tunisiens, en supplément des frais de scolarité.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP'), '2026-2027', NULL, 'registration', 800, 'EUR', 'Étudiants internationaux, en supplément des frais de scolarité.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
UPDATE curriculum SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP') AND academic_year = '2026-2027';
INSERT INTO subject (code, name) VALUES ('ING-GP-001', 'Préparation à la certification DELF B2 01') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-002', 'Culture Entrepreneuriale') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-003', 'Méthodologie de recherche scientifique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-004', 'Mathématique pour l''ingénieur') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-005', 'Statistiques et recherche Opérationnelle') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-006', 'Electrotechnique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-007', 'Chimie appliquée') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-008', 'Polymères et mise en œuvre des polymères') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-009', 'Transfert de chaleur') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-010', 'Thermodynamiques appliquées') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-011', 'Mécanique des fluides') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-012', 'Transfert de Matière') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-013', 'Conception Assistée par Ordinateur 01') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-014', 'Introduction à l''intelligence artificielle') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-015', 'Préparation au certification DELF B2 02') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-016', 'Accompagnement startups et création d''entreprise') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-017', 'Analyse numérique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-018', 'Automatique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-019', 'Instrumentation et métrologie') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-020', 'Thermochimie et cinétique chimique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-021', 'Procédés Agroalimentaires') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-022', 'Industries pharmaceutiques et cosmétologie') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-023', 'Mécanique et physique des matériaux') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-024', 'Fabrication additive (prototypage rapide)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-025', 'Énergie verte') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-026', 'Technologies de traitement des eaux') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-027', 'Traitement des déchets solides') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-028', 'Gestion de projet assistée par ordinateur') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-029', 'Distillation - Rectification') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-030', 'Absorption/Désorption') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-031', 'Opérations solides - fluides') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-032', 'Extraction par solvant') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-033', 'Planification des expériences') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-034', 'Projet de fin d''année') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-035', 'Qualités et normes industrielles') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-036', 'Efficacité énergétique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-037', 'Production du froid et climatisation') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-038', 'Technologie des turbomachines') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-039', 'Génie de la réaction chimique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-040', 'Corrosion et traitement des surfaces') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-041', 'Traitement des effluents gazeux') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-042', 'Préparation à la certification IELTS 01') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-043', 'Analyse économique de l''innovation technologique et circulaire') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-044', 'Opérations unitaires') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-045', 'Adsorption') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-046', 'Fluidisation') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-047', 'Technologie d''extraction et de raffinage des huiles végétales') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-048', 'Séchage et lyophilisation') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-049', 'Bilan - Analyse fonctionnelle des procédés') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-050', 'Mini projet industriel') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-051', 'Revit MEP') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-052', 'Conception Assistée par ordinateur 02') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-053', 'Simulation des procédés') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-054', 'Informatique industrielle') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-055', 'Échangeurs de chaleur') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-056', 'Dimensionnement en traitement des eaux') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-057', 'Digital Marketing') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-058', 'Préparation à la certification IELTS 02') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-059', 'Préparation professionnelle de carrière et validation de CV') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-060', 'Préparation au certificat IELTS 03') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-061', 'HSE Préparation à la certification') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-062', 'Étude techno-économique des processus') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-063', 'Méthodes numériques : CFD') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-064', 'Projet innovant d''IA/IoT') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-065', 'Technologie des appareils en génie chimique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-066', 'Caractéristiques et fonctionnement des chaudières') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-067', 'Techniques de mélange et de séparation') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-068', 'Workshop en génie Énergétique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-069', 'Énergie électrochimique - Ingénierie des piles à combustible') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-070', 'Simulation avancée en génie énergétique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-071', 'Combustion, pyrolyse, gazéification') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-072', 'Dimensionnement des systèmes solaires') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-073', 'Audit énergétique - Préparation à la certification ISO 50001') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-074', 'Workshop en génie environnement') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-075', 'Procédés de dépollution') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-076', 'Analyse et qualité de l''eau') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-077', 'Procédés d''oxydation et traitements avancés') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-078', 'Microbiologie environnementale') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-079', 'Système de management environnemental - Préparation à la certification ISO14001') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-080', 'Workshop en génie pétrolier') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-081', 'Ingénierie des réservoirs') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-082', 'Ingénierie des Gaz naturels') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-083', 'Simulation avancée en génie pétrolier') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-084', 'Puit et forage') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-085', 'Audit qualité - Préparation à la certification QHSE') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-086', 'Workshop en génie agroalimentaire') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-087', 'Microbiologie alimentaire') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-088', 'Valorisation des co-produits de l''industrie agroalimentaire') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-089', 'Conservation et emballage en agroalimentaire') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-090', 'Analyse des risques et de maîtrise des points critiques (méthode HACCP)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-091', 'Management de la Sécurité Alimentaire - Préparation à la certification ISO 22000') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-092', 'Stage d''initiation') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-093', 'Stage de perfectionnement') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GP-094', 'PFE') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO curriculum (program_id, specialty_id, academic_year, version, description, is_active)
SELECT (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP'), NULL, '2026-2027',
  coalesce((SELECT max(version) FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP')
            AND specialty_id IS NOT DISTINCT FROM NULL AND academic_year = '2026-2027'), 0) + 1,
  'Tronc commun — plan d''études officiel IIT (base de connaissances)', true;
INSERT INTO curriculum_subject (curriculum_id, subject_id, study_year, semester, credits, is_mandatory)
SELECT (SELECT id FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP') AND specialty_id IS NOT DISTINCT FROM NULL AND academic_year = '2026-2027' AND is_active), s.id, v.y, v.sem, v.cr::smallint, v.mand FROM (VALUES
  ('ING-GP-001', 1, 1, 3, true),
  ('ING-GP-002', 1, 1, 1, true),
  ('ING-GP-003', 1, 1, 1, true),
  ('ING-GP-004', 1, 1, 3, true),
  ('ING-GP-005', 1, 1, 3, true),
  ('ING-GP-006', 1, 1, 2, true),
  ('ING-GP-007', 1, 1, 1, true),
  ('ING-GP-008', 1, 1, 2, true),
  ('ING-GP-009', 1, 1, 3, true),
  ('ING-GP-010', 1, 1, 2, true),
  ('ING-GP-011', 1, 1, 3, true),
  ('ING-GP-012', 1, 1, 3, true),
  ('ING-GP-013', 1, 1, 2, true),
  ('ING-GP-014', 1, 1, 2, true),
  ('ING-GP-015', 1, 2, 3, true),
  ('ING-GP-016', 1, 2, 1, true),
  ('ING-GP-017', 1, 2, 2, true),
  ('ING-GP-018', 1, 2, 2, true),
  ('ING-GP-019', 1, 2, 2, true),
  ('ING-GP-020', 1, 2, 1, true),
  ('ING-GP-021', 1, 2, 3, true),
  ('ING-GP-022', 1, 2, 3, true),
  ('ING-GP-023', 1, 2, 2, true),
  ('ING-GP-024', 1, 2, 1, true),
  ('ING-GP-025', 1, 2, 2, true),
  ('ING-GP-026', 1, 2, 3, true),
  ('ING-GP-027', 1, 2, 2, true),
  ('ING-GP-028', 1, 2, 2, true),
  ('ING-GP-029', 2, 3, 2, true),
  ('ING-GP-030', 2, 3, 2, true),
  ('ING-GP-031', 2, 3, 3, true),
  ('ING-GP-032', 2, 3, 2, true),
  ('ING-GP-033', 2, 3, 1, true),
  ('ING-GP-034', 2, 3, 2, true),
  ('ING-GP-035', 2, 3, 1, true),
  ('ING-GP-036', 2, 3, 2, true),
  ('ING-GP-037', 2, 3, 2, true),
  ('ING-GP-038', 2, 3, 2, true),
  ('ING-GP-039', 2, 3, 3, true),
  ('ING-GP-040', 2, 3, 2, true),
  ('ING-GP-041', 2, 3, 2, true),
  ('ING-GP-042', 2, 3, 2, true),
  ('ING-GP-043', 2, 3, 1, true),
  ('ING-GP-044', 2, 4, 2, true),
  ('ING-GP-045', 2, 4, 2, true),
  ('ING-GP-046', 2, 4, 2, true),
  ('ING-GP-047', 2, 4, 2, true),
  ('ING-GP-048', 2, 4, 2, true),
  ('ING-GP-049', 2, 4, 3, true),
  ('ING-GP-050', 2, 4, 2, true),
  ('ING-GP-051', 2, 4, 2, true),
  ('ING-GP-052', 2, 4, 2, true),
  ('ING-GP-053', 2, 4, 3, true),
  ('ING-GP-054', 2, 4, 2, true),
  ('ING-GP-055', 2, 4, 2, true),
  ('ING-GP-056', 2, 4, 2, true),
  ('ING-GP-057', 2, 4, 1, true),
  ('ING-GP-058', 2, 4, 2, true),
  ('ING-GP-059', 3, 5, 1, true),
  ('ING-GP-060', 3, 5, 2, true),
  ('ING-GP-061', 3, 5, 2, true),
  ('ING-GP-062', 3, 5, 1, true),
  ('ING-GP-063', 3, 5, 2, true),
  ('ING-GP-064', 3, 5, 2, true),
  ('ING-GP-065', 3, 5, 2, true),
  ('ING-GP-066', 3, 5, 2, true),
  ('ING-GP-067', 3, 5, 3, true),
  ('ING-GP-092', 3, 6, 3, true),
  ('ING-GP-093', 3, 6, 3, true),
  ('ING-GP-094', 3, 6, 24, true)
) v(code, y, sem, cr, mand) JOIN subject s ON s.code = v.code;
INSERT INTO curriculum (program_id, specialty_id, academic_year, version, description, is_active)
SELECT (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP'), (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP') AND name = 'Énergétique'), '2026-2027',
  coalesce((SELECT max(version) FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP')
            AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP') AND name = 'Énergétique') AND academic_year = '2026-2027'), 0) + 1,
  'Parcours Énergétique — plan d''études officiel IIT (base de connaissances) ; s''ajoute au tronc commun de la formation', true;
INSERT INTO curriculum_subject (curriculum_id, subject_id, study_year, semester, credits, is_mandatory)
SELECT (SELECT id FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP') AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP') AND name = 'Énergétique') AND academic_year = '2026-2027' AND is_active), s.id, v.y, v.sem, v.cr::smallint, v.mand FROM (VALUES
  ('ING-GP-068', 3, 5, 3, true),
  ('ING-GP-069', 3, 5, 2, true),
  ('ING-GP-070', 3, 5, 2, true),
  ('ING-GP-071', 3, 5, 2, true),
  ('ING-GP-072', 3, 5, 2, true),
  ('ING-GP-073', 3, 5, 2, true)
) v(code, y, sem, cr, mand) JOIN subject s ON s.code = v.code;
INSERT INTO curriculum (program_id, specialty_id, academic_year, version, description, is_active)
SELECT (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP'), (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP') AND name = 'Environnement'), '2026-2027',
  coalesce((SELECT max(version) FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP')
            AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP') AND name = 'Environnement') AND academic_year = '2026-2027'), 0) + 1,
  'Parcours Environnement — plan d''études officiel IIT (base de connaissances) ; s''ajoute au tronc commun de la formation', true;
INSERT INTO curriculum_subject (curriculum_id, subject_id, study_year, semester, credits, is_mandatory)
SELECT (SELECT id FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP') AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP') AND name = 'Environnement') AND academic_year = '2026-2027' AND is_active), s.id, v.y, v.sem, v.cr::smallint, v.mand FROM (VALUES
  ('ING-GP-074', 3, 5, 3, true),
  ('ING-GP-075', 3, 5, 2, true),
  ('ING-GP-076', 3, 5, 2, true),
  ('ING-GP-077', 3, 5, 2, true),
  ('ING-GP-078', 3, 5, 2, true),
  ('ING-GP-079', 3, 5, 2, true)
) v(code, y, sem, cr, mand) JOIN subject s ON s.code = v.code;
INSERT INTO curriculum (program_id, specialty_id, academic_year, version, description, is_active)
SELECT (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP'), (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP') AND name = 'Pétrole'), '2026-2027',
  coalesce((SELECT max(version) FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP')
            AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP') AND name = 'Pétrole') AND academic_year = '2026-2027'), 0) + 1,
  'Parcours Pétrole — plan d''études officiel IIT (base de connaissances) ; s''ajoute au tronc commun de la formation', true;
INSERT INTO curriculum_subject (curriculum_id, subject_id, study_year, semester, credits, is_mandatory)
SELECT (SELECT id FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP') AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP') AND name = 'Pétrole') AND academic_year = '2026-2027' AND is_active), s.id, v.y, v.sem, v.cr::smallint, v.mand FROM (VALUES
  ('ING-GP-080', 3, 5, 3, true),
  ('ING-GP-081', 3, 5, 2, true),
  ('ING-GP-082', 3, 5, 2, true),
  ('ING-GP-083', 3, 5, 2, true),
  ('ING-GP-084', 3, 5, 2, true),
  ('ING-GP-085', 3, 5, 2, true)
) v(code, y, sem, cr, mand) JOIN subject s ON s.code = v.code;
INSERT INTO curriculum (program_id, specialty_id, academic_year, version, description, is_active)
SELECT (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP'), (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP') AND name = 'Agroalimentaire'), '2026-2027',
  coalesce((SELECT max(version) FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP')
            AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP') AND name = 'Agroalimentaire') AND academic_year = '2026-2027'), 0) + 1,
  'Parcours Agroalimentaire — plan d''études officiel IIT (base de connaissances) ; s''ajoute au tronc commun de la formation', true;
INSERT INTO curriculum_subject (curriculum_id, subject_id, study_year, semester, credits, is_mandatory)
SELECT (SELECT id FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP') AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GP') AND name = 'Agroalimentaire') AND academic_year = '2026-2027' AND is_active), s.id, v.y, v.sem, v.cr::smallint, v.mand FROM (VALUES
  ('ING-GP-086', 3, 5, 3, true),
  ('ING-GP-087', 3, 5, 2, true),
  ('ING-GP-088', 3, 5, 2, true),
  ('ING-GP-089', 3, 5, 2, true),
  ('ING-GP-090', 3, 5, 2, true),
  ('ING-GP-091', 3, 5, 2, true)
) v(code, y, sem, cr, mand) JOIN subject s ON s.code = v.code;

-- IIT ING-GIND ------------------------------------------------------------------------
INSERT INTO program (institution_id, code, name, description, cycle, duration_years, degree, capacity,
                     teaching_languages, career_outcomes, is_active)
SELECT id, 'ING-GIND', 'Cycle Ingénieur en Génie Industriel',
       'Former des ingénieurs en Génie Industriel capables d''analyser un système réel ou virtuel lié à un problème précis, de le résoudre et de l''exploiter en y apportant les modifications utiles pour augmenter ses performances. 1re et 2e années (S1–S4) : Tronc commun (méthodes quantitatives, informatique, génie industriel, gestion de production, qualité, supply chain, ERP, projets de fin d''année PFA1 et PFA2, préparations aux certifications DELF 1/2 et IELTS 1/2). 3e année (S5–S6) : Tronc commun + parcours optionnels en S5 (Outils d''aide à la décision, Énergétique) incluant des ateliers pratiques et préparations aux normes ISO 19011, ISO 45001 et ISO 50001, suivis en S6 des stages et du Projet de Fin d''Études (PFE). Optimisation des processus : Identifier, modéliser et analyser les processus de fabrication et les opérations pour améliorer efficacité, productivité et rentabilité. Gestion de la chaîne d''approvisionnement : Planification, approvisionnement, fabrication, distribution et logistique pour optimiser les flux de matériaux et d''informations. Gestion de la qualité : Contrôle statistique de la qualité, techniques d''assurance qualité et normes de certification. Gestion de projet : Planifier, exécuter et contrôler des projets d''amélioration des processus et systèmes industriels (délais, coûts, qualité). Ingénierie des systèmes : Concevoir, analyser et optimiser des systèmes complexes intégrant des composantes humaines, techniques, organisationnelles, économiques, sociales et environnementales. Utilisation des outils d''analyse : Statistiques, simulation, optimisation, méthodes quantitatives et logiciels spécialisés.',
       'engineering', 3, 'Diplôme National d''Ingénieur en Génie Industriel', NULL, ARRAY['fr']::text[],
       'Industrie manufacturière (automobile, aéronautique, électronique, agroalimentaire, biens de consommation) : Ingénieur méthodes et procédés, Ingénieur qualité, Ingénieur production, Ingénieur amélioration continue (Lean, Six Sigma) — optimiser les procédés, réduire les coûts, améliorer qualité/productivité, déployer Lean/Six Sigma. Logistique et supply chain : Ingénieur logistique, Ingénieur planification / ordonnancement, Responsable supply chain — concevoir/optimiser les flux logistiques, planifier la production et les approvisionnements, réduire délais et coûts. Services de santé : Ingénieur organisation hospitalière, Ingénieur qualité et performance en santé, Responsable gestion des flux et des stocks hospitaliers — améliorer les processus hospitaliers, gérer stocks/équipements médicaux, planifier les ressources et optimiser les soins. Consulting en gestion et ingénierie : Consultant en organisation industrielle, Consultant en optimisation des processus, Expert en productivité — diagnostiquer les problèmes opérationnels, proposer des solutions d''optimisation, accompagner la transformation organisationnelle. Technologies de l''information et de la communication (TIC) : Ingénieur intégration de systèmes industriels, Chef de projet digitalisation industrielle, Analyste systèmes d''information industriels — intégrer des systèmes informatiques, automatiser/digitaliser la production, optimiser les SI industriels. Énergie et environnement : Ingénieur optimisation énergétique, Ingénieur développement durable, Responsable performance énergétique industrielle — concevoir des systèmes énergétiques durables, optimiser les consommations d''énergie, réduire l''impact environnemental.', true
FROM institution WHERE code = 'IIT'
ON CONFLICT (institution_id, code) DO UPDATE SET name = EXCLUDED.name, description = EXCLUDED.description,
  cycle = EXCLUDED.cycle, duration_years = EXCLUDED.duration_years, degree = EXCLUDED.degree,
  capacity = NULL, teaching_languages = EXCLUDED.teaching_languages,
  career_outcomes = EXCLUDED.career_outcomes, is_active = true;
INSERT INTO specialty (program_id, name, description, is_active) VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GIND'), 'Outils d''aide à la décision', NULL, true)
ON CONFLICT (program_id, name) DO UPDATE SET description = coalesce(EXCLUDED.description, specialty.description), is_active = true;
INSERT INTO specialty (program_id, name, description, is_active) VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GIND'), 'Énergétique', NULL, true)
ON CONFLICT (program_id, name) DO UPDATE SET description = coalesce(EXCLUDED.description, specialty.description), is_active = true;
UPDATE specialty SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GIND') AND name <> ALL(ARRAY['Outils d''aide à la décision', 'Énergétique']::text[]);
UPDATE admission_requirement SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GIND') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE tuition_fee SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GIND') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE payment_plan SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GIND') AND status <> 'archived' AND published_by_id IS NULL;
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GIND'), 'prerequisite', 'prior_diploma', 'Diplôme du cycle préparatoire (MP, PC ou PT).', NULL,
  (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'PREPA-INT'), NULL, false, 1, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GIND'), 'prerequisite', 'prior_diploma', 'Ou une Licence dans une spécialité éligible (liste à confirmer auprès de l''IIT).', NULL,
  NULL, NULL, false, 2, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GIND'), 'admission', 'other', 'Accès également possible avec un Mastère.', NULL,
  NULL, NULL, false, 3, 'published', DATE '2026-09-01', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GIND'), '2026-2027', 1, 'tuition', 611, 'TND', 'Étudiants tunisiens. 1re année, à titre indicatif (« / 9 mois » selon la fiche officielle). Majoration annuelle de 5 % à partir de la 2e année. Pour un montant à jour, contacter l''IIT.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GIND'), '2026-2027', 1, 'tuition', 234, 'EUR', 'Étudiants internationaux. 1re année, à titre indicatif (« / 9 mois » selon la fiche officielle). Majoration annuelle de 5 % à partir de la 2e année. Pour un montant à jour, contacter l''IIT.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GIND'), '2026-2027', NULL, 'registration', 800, 'TND', 'Étudiants tunisiens, en supplément des frais de scolarité.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GIND'), '2026-2027', NULL, 'registration', 800, 'EUR', 'Étudiants internationaux, en supplément des frais de scolarité.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
UPDATE curriculum SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GIND') AND academic_year = '2026-2027';
INSERT INTO subject (code, name) VALUES ('ING-GIND-001', 'Math pour l''ingénieur 1') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-002', 'Probabilité et statistique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-003', 'Recherche opérationnelle 1') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-004', 'Programmation procédurale') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-005', 'Atelier de calcul scientifique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-006', 'Conception des systèmes d''information') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-007', 'Machines électriques') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-008', 'Mesure et instrumentation') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-009', 'Mécanique des fluides') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-010', 'Introduction au génie industriel') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-011', 'Transfert thermique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-012', 'Culture entrepreneuriale') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-013', 'Préparation à la certification Delf1') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-014', 'Math pour l''ingénieur 2') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-015', 'Statistiques inférentielles') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-016', 'Analyse numérique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-017', 'Bases de données') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-018', 'Polymère') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-019', 'Prévision de la demande') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-020', 'Gestion de production et de stock') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-021', 'Thermodynamique appliquée et machines Thermiques') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-022', 'Processus industriels') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-023', 'Management de la qualité et de l''environnement') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-024', 'Accompagnement des startups et création d''entreprises') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-025', 'Préparation à la certification Delf2') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-026', 'Méthodologie de recherche / PFA1') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-027', 'Electronique Industrielle') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-028', 'Traitement de Signal') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-029', 'Informatique Industrielle') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-030', 'Développement d''une application de gestion') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-031', 'Méthodes et outils de conception (CAO)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-032', 'Supply-Chain management') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-033', 'Gestion de la maintenance / GMAO') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-034', 'Ingénierie des systèmes industriels 1 : Conception d''atelier') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-035', 'Econométrie') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-036', 'Comptabilité générale et analytique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-037', 'Préparation à la certification IELTS 1') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-038', 'Analyse économique des projets innovants') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-039', 'Recherche opérationnelle 2') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-040', 'Modélisation des Processus Stochastiques') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-041', 'Automatique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-042', 'Technologies Cloud et Big data') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-043', 'Mécanique des matériaux') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-044', 'Procédés de Production Mécanique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-045', 'ERP') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-046', 'Systèmes industriels II : planification et Ordonnancement') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-047', 'Contrôle Interne et Procédures') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-048', 'Fiabilité et Maintenance Prédictive des systèmes') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-049', 'Analyse de la valeur') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-050', 'Initiation à la gestion financière') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-051', 'Accompagnement des startups et création d''entreprise') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-052', 'Préparation à la Certification IELTS 2') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-053', 'PFA2') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-054', 'Analyse des données') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-055', 'Simulation des systèmes industriels') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-056', 'Workshops en génie industriel 1 (atelier ordo-maintenance, ISO 19011)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-057', 'Logistique de transport et de distribution + techniques de production') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-058', 'Théorie des graphes et projet métaheuristiques') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-059', 'Maitrise statistique de la qualité et TQM') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-060', 'Management de projets et Méthodologie agile : SCRUM') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-061', 'Santé et Sécurité de travail (ISO 45001)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-062', 'Workshops en génie industriel 2 : Power BI - SAP cloud analytics') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-063', 'Intelligence Artificielle appliquée en Optimisation et en Robotique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-064', 'Data Mining et informatique décisionnelle') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-065', 'Préparation à la carrière professionnelle et validation du CV') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-066', 'Droit de travail et propriété Industrielle') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-067', 'Préparation à la certification IELTS 3') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-068', 'Business plan et stratégie Entreprise') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-069', 'Marketing Industriel') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-070', 'Théorie de la décision et méthodes multicritères') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-071', 'Internet Of Things (IOT)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-072', 'Workshop en énergétique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-073', 'Dimensionnement des systèmes solaires') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-074', 'Audit énergétique ISO 50001') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-075', 'Stage d''Initiation') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-076', 'Stage de Perfectionnement') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GIND-077', 'PFE') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO curriculum (program_id, specialty_id, academic_year, version, description, is_active)
SELECT (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GIND'), NULL, '2026-2027',
  coalesce((SELECT max(version) FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GIND')
            AND specialty_id IS NOT DISTINCT FROM NULL AND academic_year = '2026-2027'), 0) + 1,
  'Tronc commun — plan d''études officiel IIT (base de connaissances)', true;
INSERT INTO curriculum_subject (curriculum_id, subject_id, study_year, semester, credits, is_mandatory)
SELECT (SELECT id FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GIND') AND specialty_id IS NOT DISTINCT FROM NULL AND academic_year = '2026-2027' AND is_active), s.id, v.y, v.sem, v.cr::smallint, v.mand FROM (VALUES
  ('ING-GIND-001', 1, 1, 3, true),
  ('ING-GIND-002', 1, 1, 2, true),
  ('ING-GIND-003', 1, 1, 2, true),
  ('ING-GIND-004', 1, 1, 2, true),
  ('ING-GIND-005', 1, 1, 3, true),
  ('ING-GIND-006', 1, 1, 2, true),
  ('ING-GIND-007', 1, 1, 2, true),
  ('ING-GIND-008', 1, 1, 3, true),
  ('ING-GIND-009', 1, 1, 2, true),
  ('ING-GIND-010', 1, 1, 3, true),
  ('ING-GIND-011', 1, 1, 2, true),
  ('ING-GIND-012', 1, 1, 1, true),
  ('ING-GIND-013', 1, 1, 3, true),
  ('ING-GIND-014', 1, 2, 3, true),
  ('ING-GIND-015', 1, 2, 2, true),
  ('ING-GIND-016', 1, 2, 3, true),
  ('ING-GIND-017', 1, 2, 2, true),
  ('ING-GIND-018', 1, 2, 2, true),
  ('ING-GIND-019', 1, 2, 2, true),
  ('ING-GIND-020', 1, 2, 3, true),
  ('ING-GIND-021', 1, 2, 2, true),
  ('ING-GIND-022', 1, 2, 2, true),
  ('ING-GIND-023', 1, 2, 3, true),
  ('ING-GIND-024', 1, 2, 2, true),
  ('ING-GIND-025', 1, 2, 3, true),
  ('ING-GIND-026', 1, 2, 1, true),
  ('ING-GIND-027', 2, 3, 2, true),
  ('ING-GIND-028', 2, 3, 2, true),
  ('ING-GIND-029', 2, 3, 2, true),
  ('ING-GIND-030', 2, 3, 3, true),
  ('ING-GIND-031', 2, 3, 2, true),
  ('ING-GIND-032', 2, 3, 3, true),
  ('ING-GIND-033', 2, 3, 3, true),
  ('ING-GIND-034', 2, 3, 2, true),
  ('ING-GIND-035', 2, 3, 2, true),
  ('ING-GIND-036', 2, 3, 2, true),
  ('ING-GIND-037', 2, 3, 2, true),
  ('ING-GIND-038', 2, 3, 2, true),
  ('ING-GIND-039', 2, 3, 2, true),
  ('ING-GIND-040', 2, 3, 1, true),
  ('ING-GIND-041', 2, 4, 2, true),
  ('ING-GIND-042', 2, 4, 2, true),
  ('ING-GIND-043', 2, 4, 2, true),
  ('ING-GIND-044', 2, 4, 2, true),
  ('ING-GIND-045', 2, 4, 2, true),
  ('ING-GIND-046', 2, 4, 2, true),
  ('ING-GIND-047', 2, 4, 2, true),
  ('ING-GIND-048', 2, 4, 2, true),
  ('ING-GIND-049', 2, 4, 2, true),
  ('ING-GIND-050', 2, 4, 2, true),
  ('ING-GIND-051', 2, 4, 2, true),
  ('ING-GIND-052', 2, 4, 2, true),
  ('ING-GIND-053', 2, 4, 2, true),
  ('ING-GIND-054', 2, 4, 2, true),
  ('ING-GIND-055', 2, 4, 2, true),
  ('ING-GIND-056', 3, 5, 2, true),
  ('ING-GIND-057', 3, 5, 2, true),
  ('ING-GIND-058', 3, 5, 2, true),
  ('ING-GIND-059', 3, 5, 2, true),
  ('ING-GIND-060', 3, 5, 3, true),
  ('ING-GIND-061', 3, 5, 2, true),
  ('ING-GIND-062', 3, 5, 3, true),
  ('ING-GIND-063', 3, 5, 2, true),
  ('ING-GIND-064', 3, 5, 2, true),
  ('ING-GIND-065', 3, 5, 1, true),
  ('ING-GIND-066', 3, 5, 1, true),
  ('ING-GIND-067', 3, 5, 2, true),
  ('ING-GIND-068', 3, 5, 1, true),
  ('ING-GIND-075', 3, 6, 3, true),
  ('ING-GIND-076', 3, 6, 3, true),
  ('ING-GIND-077', 3, 6, 24, true)
) v(code, y, sem, cr, mand) JOIN subject s ON s.code = v.code;
INSERT INTO curriculum (program_id, specialty_id, academic_year, version, description, is_active)
SELECT (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GIND'), (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GIND') AND name = 'Outils d''aide à la décision'), '2026-2027',
  coalesce((SELECT max(version) FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GIND')
            AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GIND') AND name = 'Outils d''aide à la décision') AND academic_year = '2026-2027'), 0) + 1,
  'Parcours Outils d''aide à la décision — plan d''études officiel IIT (base de connaissances) ; s''ajoute au tronc commun de la formation', true;
INSERT INTO curriculum_subject (curriculum_id, subject_id, study_year, semester, credits, is_mandatory)
SELECT (SELECT id FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GIND') AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GIND') AND name = 'Outils d''aide à la décision') AND academic_year = '2026-2027' AND is_active), s.id, v.y, v.sem, v.cr::smallint, v.mand FROM (VALUES
  ('ING-GIND-069', 3, 5, 1, true),
  ('ING-GIND-070', 3, 5, 2, true),
  ('ING-GIND-071', 3, 5, 2, true)
) v(code, y, sem, cr, mand) JOIN subject s ON s.code = v.code;
INSERT INTO curriculum (program_id, specialty_id, academic_year, version, description, is_active)
SELECT (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GIND'), (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GIND') AND name = 'Énergétique'), '2026-2027',
  coalesce((SELECT max(version) FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GIND')
            AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GIND') AND name = 'Énergétique') AND academic_year = '2026-2027'), 0) + 1,
  'Parcours Énergétique — plan d''études officiel IIT (base de connaissances) ; s''ajoute au tronc commun de la formation', true;
INSERT INTO curriculum_subject (curriculum_id, subject_id, study_year, semester, credits, is_mandatory)
SELECT (SELECT id FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GIND') AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GIND') AND name = 'Énergétique') AND academic_year = '2026-2027' AND is_active), s.id, v.y, v.sem, v.cr::smallint, v.mand FROM (VALUES
  ('ING-GIND-072', 3, 5, 2, true),
  ('ING-GIND-073', 3, 5, 2, true),
  ('ING-GIND-074', 3, 5, 1, true)
) v(code, y, sem, cr, mand) JOIN subject s ON s.code = v.code;

-- IIT ING-GM --------------------------------------------------------------------------
INSERT INTO program (institution_id, code, name, description, cycle, duration_years, degree, capacity,
                     teaching_languages, career_outcomes, is_active)
SELECT id, 'ING-GM', 'Cycle Ingénieur en Génie Mécanique',
       'Former des ingénieurs en Génie Mécanique maîtrisant l''étude des systèmes au sens physique (mouvement, déformation, équilibre, métallurgie) et technique (mécanisme) pour concevoir et développer des produits et systèmes mécaniques variés. 3 ans (6 semestres : S1 à S6), incluant des modules fondamentaux/techniques, des préparations aux certifications DELF et IELTS, des ateliers/projets et, en 3e année (S5), des modules optionnels au choix (Mécatronique, Énergie, Industrie 4.0), suivis des stages et du projet de fin d''année en S6.',
       'engineering', 3, 'Diplôme National d''Ingénieur en Génie Mécanique', NULL, ARRAY['fr']::text[],
       'Ingénieur en Maintenance (maintenance corrective et préventive pour le bon fonctionnement de la production). Ingénieur de Production (analyse des besoins mécaniques, contrôle qualité, management d''équipes et optimisation des processus). Ingénieur Bureau d''Études ou Contrôle (conformité réglementaire des produits/services et coordination client). Ingénieur des Matériaux (conception et choix des matériaux pour l''innovation, maîtrise des coûts et conformité aux normes). Ingénieur en Mécatronique (systèmes intégrés intelligents pour l''automobile, l''aéronautique et l''énergie). Ingénieur en Recherche et Développement (conception de nouveaux produits, services ou processus d''innovation). Ingénieur en Construction Métallique (bâtiments industriels et structures métalliques conformes aux normes de sécurité). Ingénieur en Gestion de Projet (supervision d''équipes sur des projets complexes, valeur technique et financière). Ingénieur Énergie (efficacité énergétique, conception, rénovation et gestion de projets énergétiques).', true
FROM institution WHERE code = 'IIT'
ON CONFLICT (institution_id, code) DO UPDATE SET name = EXCLUDED.name, description = EXCLUDED.description,
  cycle = EXCLUDED.cycle, duration_years = EXCLUDED.duration_years, degree = EXCLUDED.degree,
  capacity = NULL, teaching_languages = EXCLUDED.teaching_languages,
  career_outcomes = EXCLUDED.career_outcomes, is_active = true;
INSERT INTO specialty (program_id, name, description, is_active) VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GM'), 'Industrie 4.0', NULL, true)
ON CONFLICT (program_id, name) DO UPDATE SET description = coalesce(EXCLUDED.description, specialty.description), is_active = true;
INSERT INTO specialty (program_id, name, description, is_active) VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GM'), 'Mécatronique', NULL, true)
ON CONFLICT (program_id, name) DO UPDATE SET description = coalesce(EXCLUDED.description, specialty.description), is_active = true;
INSERT INTO specialty (program_id, name, description, is_active) VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GM'), 'Énergie', NULL, true)
ON CONFLICT (program_id, name) DO UPDATE SET description = coalesce(EXCLUDED.description, specialty.description), is_active = true;
UPDATE specialty SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GM') AND name <> ALL(ARRAY['Industrie 4.0', 'Mécatronique', 'Énergie']::text[]);
UPDATE admission_requirement SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GM') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE tuition_fee SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GM') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE payment_plan SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GM') AND status <> 'archived' AND published_by_id IS NULL;
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GM'), 'prerequisite', 'prior_diploma', 'Diplôme du cycle préparatoire (MP, PC ou PT).', NULL,
  (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'PREPA-INT'), NULL, false, 1, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GM'), 'prerequisite', 'prior_diploma', 'Ou une Licence liée au génie mécanique : maintenance industrielle, électromécanique, conception et fabrication mécaniques, conception et production intégrées, plasturgie, mécatronique, construction métallique, matériaux, hydroélectromécanique, énergie, mécanique industrielle…', NULL,
  NULL, NULL, false, 2, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GM'), 'admission', 'other', 'Accès également possible avec un Mastère.', NULL,
  NULL, NULL, false, 3, 'published', DATE '2026-09-01', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GM'), '2026-2027', 1, 'tuition', 611, 'TND', 'Étudiants tunisiens. 1re année, à titre indicatif (« / 9 mois » selon la fiche officielle). Majoration annuelle de 5 % à partir de la 2e année. Pour un montant à jour, contacter l''IIT.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GM'), '2026-2027', 1, 'tuition', 234, 'EUR', 'Étudiants internationaux. 1re année, à titre indicatif (« / 9 mois » selon la fiche officielle). Majoration annuelle de 5 % à partir de la 2e année. Pour un montant à jour, contacter l''IIT.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GM'), '2026-2027', NULL, 'registration', 800, 'TND', 'Étudiants tunisiens, en supplément des frais de scolarité.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GM'), '2026-2027', NULL, 'registration', 800, 'EUR', 'Étudiants internationaux, en supplément des frais de scolarité.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
UPDATE curriculum SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GM') AND academic_year = '2026-2027';
INSERT INTO subject (code, name) VALUES ('ING-GM-001', 'Mathématiques pour l''ingénieur') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-002', 'Informatique appliquée') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-003', 'Électrotechnique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-004', 'Conception et analyse des systèmes mécaniques 01') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-005', 'Atelier de CAO – 01') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-006', 'Atelier de dessin assisté par ordinateur') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-007', 'Mécanique des solides') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-008', 'Résistance des matériaux (RDM)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-009', 'Thermodynamique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-010', 'Matériaux 02: Polymères et composites') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-011', 'Mise en forme sans enlèvement de matière') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-012', 'Culture entrepreneuriale') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-013', 'Préparation 01 au DELF') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-014', 'Probabilités et statistiques') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-015', 'Matlab') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-016', 'Atelier de robotique 01') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-017', 'Conception et analyse des systèmes mécaniques 02') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-018', 'Atelier de CAO – 02') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-019', 'Étude, modélisation et optimisation des systèmes énergétiques renouvelables') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-020', 'Mécanique des milieux continus (MMC)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-021', 'Transferts thermiques') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-022', 'Matériaux 01: Métallurgie physique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-023', 'Modélisation et conception par la méthode des éléments finis 01') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-024', 'Mise en forme avec enlèvement de matière') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-025', 'Management de la qualité') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-026', 'Entrepreneuriat et développement de start-up') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-027', 'Méthodologie de la recherche scientifique et de la rédaction') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-028', 'Préparation 02 au DELF') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-029', 'Systèmes de transmission de puissance 01') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-030', 'Analyse des procédés de fabrication') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-031', 'Matériaux 03: Traitements thermiques') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-032', 'Modélisation et analyse par éléments finis 02') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-033', 'Mécanique des vibrations') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-034', 'Mécanique des fluides') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-035', 'Internet des objets (IoT)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-036', 'Recherche opérationnelle') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-037', 'Analyse des données') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-038', 'Systèmes industriels intelligents') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-039', 'Commande et électronique industrielle') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-040', 'Mécatronique automobile 01') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-041', 'Machines électriques') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-042', 'Préparation à la certification IELTS 01') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-043', 'Analyse économique de l''innovation technologique et circulaire') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-044', 'Transmission de puissance 02') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-045', 'Diagnostic et maintenance des systèmes mécaniques') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-046', 'Machines-outils à commande numérique (MOCN)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-047', 'Matériaux 04: Analyse et comportement des matériaux') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-048', 'Contrôle non destructif (CND)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-049', 'Procédés de soudage et métallurgie') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-050', 'Mécanique du contact et tribologie') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-051', 'Modélisation et analyse d''une structure en acier (TP: Tekla-Robot)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-052', 'Atelier 01') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-053', 'Automatisation et informatique industrielle') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-054', 'Systèmes de commande et régulation') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-055', 'Introduction à l''intelligence artificielle') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-056', 'Mesures et installations électriques') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-057', 'Préparation à la certification IELTS 02') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-058', 'Marketing (nouveau programme)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-059', 'Accompagnement à la création de start-up (ancien programme)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-060', 'Projet de fin d''année') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-061', 'Systèmes hydrauliques et pneumatiques, turbomachines') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-062', 'Conception et fabrication des appareils à pression selon les normes ASME') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-063', 'Système de management environnemental (SME – ISO 14001)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-064', 'Machines thermiques') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-065', 'Métrologie et contrôle de la qualité') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-066', 'Étude et développement des systèmes mécaniques : étude de cas') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-067', 'Association machine-capteurs') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-068', 'Conception assistée par ordinateur (CAO niveau 03)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-069', 'Mécatronique automobile (niveau 02)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-070', 'Projet Internet des Objets (IoT)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-071', 'Gestion de la production') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-072', 'Gestion de la maintenance avec études de cas') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-073', 'Technologies de fabrication additive - prototypage rapide') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-074', 'Fabrication assistée par ordinateur (FAO/CAM)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-075', 'Préparation à la carrière professionnelle et évaluation du CV') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-076', 'Ateliers pratiques 02 (Management Lean)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-077', 'Préparation à la certification IELTS 03') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-078', 'Modélisation et simulation des systèmes mécatroniques') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-079', 'Modélisation et analyse de la fiabilité des systèmes mécatroniques') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-080', 'Atelier pratique 01') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-081', 'Atelier pratique 02') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-082', 'Transferts thermiques avancés et thermodynamique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-083', 'Chauffage, ventilation et climatisation (CVC/HVAC)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-084', 'Efficacité énergétique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-085', 'Certification électrique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-086', 'Intelligence artificielle') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-087', 'Visualisation de données avec Python') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-088', 'Internet des objets avancé') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-089', 'Atelier de réalité virtuelle') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-090', 'Stage industriel') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-091', 'Stage avancé') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('ING-GM-092', 'Projet de fin d''année (PFA)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO curriculum (program_id, specialty_id, academic_year, version, description, is_active)
SELECT (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GM'), NULL, '2026-2027',
  coalesce((SELECT max(version) FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GM')
            AND specialty_id IS NOT DISTINCT FROM NULL AND academic_year = '2026-2027'), 0) + 1,
  'Tronc commun — plan d''études officiel IIT (base de connaissances)', true;
INSERT INTO curriculum_subject (curriculum_id, subject_id, study_year, semester, credits, is_mandatory)
SELECT (SELECT id FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GM') AND specialty_id IS NOT DISTINCT FROM NULL AND academic_year = '2026-2027' AND is_active), s.id, v.y, v.sem, v.cr::smallint, v.mand FROM (VALUES
  ('ING-GM-001', 1, 1, 3, true),
  ('ING-GM-002', 1, 1, 3, true),
  ('ING-GM-003', 1, 1, 3, true),
  ('ING-GM-004', 1, 1, 2, true),
  ('ING-GM-005', 1, 1, 2, true),
  ('ING-GM-006', 1, 1, 2, true),
  ('ING-GM-007', 1, 1, 2, true),
  ('ING-GM-008', 1, 1, 3, true),
  ('ING-GM-009', 1, 1, 2, true),
  ('ING-GM-010', 1, 1, 3, true),
  ('ING-GM-011', 1, 1, 2, true),
  ('ING-GM-012', 1, 1, 1, true),
  ('ING-GM-013', 1, 1, 2, true),
  ('ING-GM-014', 1, 2, 2, true),
  ('ING-GM-015', 1, 2, 2, true),
  ('ING-GM-016', 1, 2, 2, true),
  ('ING-GM-017', 1, 2, 2, true),
  ('ING-GM-018', 1, 2, 2, true),
  ('ING-GM-019', 1, 2, 3, true),
  ('ING-GM-020', 1, 2, 2, true),
  ('ING-GM-021', 1, 2, 3, true),
  ('ING-GM-022', 1, 2, 2, true),
  ('ING-GM-023', 1, 2, 2, true),
  ('ING-GM-024', 1, 2, 2, true),
  ('ING-GM-025', 1, 2, 2, true),
  ('ING-GM-026', 1, 2, 1, true),
  ('ING-GM-027', 1, 2, 1, true),
  ('ING-GM-028', 1, 2, 2, true),
  ('ING-GM-029', 2, 3, 2, true),
  ('ING-GM-030', 2, 3, 2, true),
  ('ING-GM-031', 2, 3, 2, true),
  ('ING-GM-032', 2, 3, 2, true),
  ('ING-GM-033', 2, 3, 2, true),
  ('ING-GM-034', 2, 3, 2, true),
  ('ING-GM-035', 2, 3, 1, true),
  ('ING-GM-036', 2, 3, 2, true),
  ('ING-GM-037', 2, 3, 2, true),
  ('ING-GM-038', 2, 3, 2, true),
  ('ING-GM-039', 2, 3, 2, true),
  ('ING-GM-040', 2, 3, 2, true),
  ('ING-GM-041', 2, 3, 2, true),
  ('ING-GM-042', 2, 3, 2, true),
  ('ING-GM-043', 2, 3, 1, true),
  ('ING-GM-044', 2, 4, 2, true),
  ('ING-GM-045', 2, 4, 2, true),
  ('ING-GM-046', 2, 4, 2, true),
  ('ING-GM-047', 2, 4, 2, true),
  ('ING-GM-048', 2, 4, 2, true),
  ('ING-GM-049', 2, 4, 2, true),
  ('ING-GM-050', 2, 4, 2, true),
  ('ING-GM-051', 2, 4, 3, true),
  ('ING-GM-052', 2, 4, 2, true),
  ('ING-GM-053', 2, 4, 2, true),
  ('ING-GM-054', 2, 4, 2, true),
  ('ING-GM-055', 2, 4, 1, true),
  ('ING-GM-056', 2, 4, 2, true),
  ('ING-GM-057', 2, 4, 2, true),
  ('ING-GM-058', 2, 4, 1, true),
  ('ING-GM-059', 2, 4, 1, true),
  ('ING-GM-060', 2, 4, 3, true),
  ('ING-GM-061', 3, 5, 2, true),
  ('ING-GM-062', 3, 5, 1, true),
  ('ING-GM-063', 3, 5, 1, true),
  ('ING-GM-064', 3, 5, 1, true),
  ('ING-GM-065', 3, 5, 1, true),
  ('ING-GM-066', 3, 5, 2, true),
  ('ING-GM-067', 3, 5, 2, true),
  ('ING-GM-068', 3, 5, 2, true),
  ('ING-GM-069', 3, 5, 2, true),
  ('ING-GM-070', 3, 5, 1, true),
  ('ING-GM-071', 3, 5, 1, true),
  ('ING-GM-072', 3, 5, 2, true),
  ('ING-GM-073', 3, 5, 1, true),
  ('ING-GM-074', 3, 5, 2, true),
  ('ING-GM-075', 3, 5, 1, true),
  ('ING-GM-076', 3, 5, 2, true),
  ('ING-GM-077', 3, 5, 1, true),
  ('ING-GM-090', 3, 6, 3, true),
  ('ING-GM-091', 3, 6, 3, true),
  ('ING-GM-092', 3, 6, 24, true)
) v(code, y, sem, cr, mand) JOIN subject s ON s.code = v.code;
INSERT INTO curriculum (program_id, specialty_id, academic_year, version, description, is_active)
SELECT (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GM'), (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GM') AND name = 'Mécatronique'), '2026-2027',
  coalesce((SELECT max(version) FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GM')
            AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GM') AND name = 'Mécatronique') AND academic_year = '2026-2027'), 0) + 1,
  'Parcours Mécatronique — plan d''études officiel IIT (base de connaissances) ; s''ajoute au tronc commun de la formation', true;
INSERT INTO curriculum_subject (curriculum_id, subject_id, study_year, semester, credits, is_mandatory)
SELECT (SELECT id FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GM') AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GM') AND name = 'Mécatronique') AND academic_year = '2026-2027' AND is_active), s.id, v.y, v.sem, v.cr::smallint, v.mand FROM (VALUES
  ('ING-GM-078', 3, 5, 2, true),
  ('ING-GM-079', 3, 5, 1, true),
  ('ING-GM-080', 3, 5, 1, true)
) v(code, y, sem, cr, mand) JOIN subject s ON s.code = v.code;
INSERT INTO curriculum (program_id, specialty_id, academic_year, version, description, is_active)
SELECT (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GM'), (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GM') AND name = 'Énergie'), '2026-2027',
  coalesce((SELECT max(version) FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GM')
            AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GM') AND name = 'Énergie') AND academic_year = '2026-2027'), 0) + 1,
  'Parcours Énergie — plan d''études officiel IIT (base de connaissances) ; s''ajoute au tronc commun de la formation', true;
INSERT INTO curriculum_subject (curriculum_id, subject_id, study_year, semester, credits, is_mandatory)
SELECT (SELECT id FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GM') AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GM') AND name = 'Énergie') AND academic_year = '2026-2027' AND is_active), s.id, v.y, v.sem, v.cr::smallint, v.mand FROM (VALUES
  ('ING-GM-081', 3, 5, 1, true),
  ('ING-GM-082', 3, 5, 2, true),
  ('ING-GM-083', 3, 5, 1, true),
  ('ING-GM-084', 3, 5, 1, true)
) v(code, y, sem, cr, mand) JOIN subject s ON s.code = v.code;
INSERT INTO curriculum (program_id, specialty_id, academic_year, version, description, is_active)
SELECT (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GM'), (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GM') AND name = 'Industrie 4.0'), '2026-2027',
  coalesce((SELECT max(version) FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GM')
            AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GM') AND name = 'Industrie 4.0') AND academic_year = '2026-2027'), 0) + 1,
  'Parcours Industrie 4.0 — plan d''études officiel IIT (base de connaissances) ; s''ajoute au tronc commun de la formation', true;
INSERT INTO curriculum_subject (curriculum_id, subject_id, study_year, semester, credits, is_mandatory)
SELECT (SELECT id FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GM') AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'ING-GM') AND name = 'Industrie 4.0') AND academic_year = '2026-2027' AND is_active), s.id, v.y, v.sem, v.cr::smallint, v.mand FROM (VALUES
  ('ING-GM-085', 3, 5, 1, true),
  ('ING-GM-086', 3, 5, 1, true),
  ('ING-GM-087', 3, 5, 1, true),
  ('ING-GM-088', 3, 5, 2, true),
  ('ING-GM-089', 3, 5, 1, true)
) v(code, y, sem, cr, mand) JOIN subject s ON s.code = v.code;

-- IIT LIC-INFO ------------------------------------------------------------------------
INSERT INTO program (institution_id, code, name, description, cycle, duration_years, degree, capacity,
                     teaching_languages, career_outcomes, is_active)
SELECT id, 'LIC-INFO', 'Licence en Informatique',
       'Licence en informatique de l''IIT déclinée en quatre parcours de spécialisation, en français ou en anglais : métiers du numérique, intelligence artificielle et apprentissage par projets, avec une passerelle vers le Cycle Ingénieur de l''IIT (accrédité EURO-INF Master).',
       'bachelor', 3, 'Licence en Informatique', NULL, ARRAY['fr', 'en']::text[],
       'Big Data et Analyse de données : Data Scientist, Data Analyst, AI Engineer, Machine Learning Engineer, Data Engineer, Business Intelligence Developer, Computer Vision Engineer, Consultant en Intelligence Artificielle. Génie Logiciel & Systèmes Intelligents : Software Engineer, Full Stack Developer, Développeur Web, Développeur Mobile, Ingénieur DevOps, Analyste fonctionnel, Chef de projet informatique, Consultant en transformation digitale. Réseaux et Cybersécurité : Cybersecurity Analyst, Administrateur Réseaux, Administrateur Systèmes, Security Engineer, Consultant Cybersécurité, Auditeur Sécurité, Cloud Security Engineer, DevSecOps Engineer. Systèmes Embarqués et Internet des Objets (IoT) : Embedded Systems Engineer, IoT Engineer, Firmware Developer, Ingénieur Electronique Embarquée, Automaticien, Ingénieur Industrie 4.0, Edge AI Engineer, Consultant IoT.', true
FROM institution WHERE code = 'IIT'
ON CONFLICT (institution_id, code) DO UPDATE SET name = EXCLUDED.name, description = EXCLUDED.description,
  cycle = EXCLUDED.cycle, duration_years = EXCLUDED.duration_years, degree = EXCLUDED.degree,
  capacity = NULL, teaching_languages = EXCLUDED.teaching_languages,
  career_outcomes = EXCLUDED.career_outcomes, is_active = true;
INSERT INTO specialty (program_id, name, description, is_active) VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'LIC-INFO'), 'Big Data et Analyse de données', 'Préparer aux métiers du numérique en intégrant l''intelligence artificielle, les technologies de pointe et l''apprentissage par projets, avec une forte employabilité en Tunisie et à l''international et une passerelle vers le Cycle Ingénieur de l''IIT (accrédité EURO-INF Master). Parcours de spécialisation au sein de la Licence en Informatique (déclinée en quatre parcours de spécialisation), dispensés en français ou en anglais. Algorithmique & Programmation, Python, bases de données, Data Engineering, Data Mining, Machine Learning, Deep Learning, Computer Vision, Big Data Technologies, Business Intelligence, virtualisation & Cloud, MLOps, architectures modernes de l''IA ; compétences en développement d''applications IA, analyse/visualisation de données massives (Big Data), Machine Learning/Deep Learning, Data Engineering et bases NoSQL, Computer Vision, Business Intelligence, MLOps sur le Cloud et gestion de projets Data & IA. Matières : Algorithmique & Programmation, Python, Bases de données, Data Engineering, Data Mining, Machine Learning, Deep Learning, Computer Vision, Big Data Technologies, Business Intelligence, Virtualisation & Cloud, MLOps, Architectures modernes de l’IA. Débouchés : Data Scientist, Data Analyst, AI Engineer, Machine Learning Engineer, Data Engineer, Business Intelligence Developer, Computer Vision Engineer, Consultant en Intelligence Artificielle.', true)
ON CONFLICT (program_id, name) DO UPDATE SET description = coalesce(EXCLUDED.description, specialty.description), is_active = true;
INSERT INTO specialty (program_id, name, description, is_active) VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'LIC-INFO'), 'Génie Logiciel & Systèmes Intelligents', 'Préparer aux métiers du numérique en intégrant l''intelligence artificielle, les technologies de pointe et l''apprentissage par projets, avec une forte employabilité en Tunisie et à l''international et une passerelle vers le Cycle Ingénieur de l''IIT (accrédité EURO-INF Master). Parcours de spécialisation au sein de la Licence en Informatique (déclinée en quatre parcours de spécialisation), dispensés en français ou en anglais. Programmation orientée objet, génie logiciel, développement Web, développement mobile, bases de données, tests logiciels, services réseaux, Big Data, Business Intelligence, virtualisation & Cloud, DevOps, développement d''applications intelligentes ; compétences en conception/développement logiciel, développement Web et mobile, génie logiciel, bases de données relationnelles et NoSQL, développement Cloud, DevOps, Business Intelligence, méthodes Agile et gestion de projets. Matières : Programmation Orientée Objet, Génie Logiciel, Développement Web, Développement Mobile, Bases de données, Tests logiciels, Services Réseaux, Big Data, Business Intelligence, Virtualisation & Cloud, DevOps, Développement d’applications intelligentes. Débouchés : Software Engineer, Full Stack Developer, Développeur Web, Développeur Mobile, Ingénieur DevOps, Analyste fonctionnel, Chef de projet informatique, Consultant en transformation digitale.', true)
ON CONFLICT (program_id, name) DO UPDATE SET description = coalesce(EXCLUDED.description, specialty.description), is_active = true;
INSERT INTO specialty (program_id, name, description, is_active) VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'LIC-INFO'), 'Réseaux et Cybersécurité', 'Préparer aux métiers du numérique en intégrant l''intelligence artificielle, les technologies de pointe et l''apprentissage par projets, avec une forte employabilité en Tunisie et à l''international et une passerelle vers le Cycle Ingénieur de l''IIT (accrédité EURO-INF Master). Parcours de spécialisation au sein de la Licence en Informatique (déclinée en quatre parcours de spécialisation), dispensés en français ou en anglais. Réseaux informatiques, administration systèmes, sécurité informatique, audit des réseaux, sécurité des données, cybersécurité, sécurité des réseaux, virtualisation & Cloud, DevSecOps, sécurité IoT, architectures modernes de l''IA ; compétences en administration des réseaux, cybersécurité, audit de sécurité, sécurité des SI, sécurité Cloud, DevSecOps, protection des données et sécurité IoT. Matières : Réseaux informatiques, Administration systèmes, Sécurité informatique, Audit des réseaux, Sécurité des données, Cyber Sécurité, Sécurité des réseaux, Virtualisation & Cloud, DevSecOps, Sécurité IoT, Architectures modernes de l’IA. Débouchés : Cybersecurity Analyst, Administrateur Réseaux, Administrateur Systèmes, Security Engineer, Consultant Cybersécurité, Auditeur Sécurité, Cloud Security Engineer, DevSecOps Engineer.', true)
ON CONFLICT (program_id, name) DO UPDATE SET description = coalesce(EXCLUDED.description, specialty.description), is_active = true;
INSERT INTO specialty (program_id, name, description, is_active) VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'LIC-INFO'), 'Systèmes Embarqués et Internet des Objets (IoT)', 'Préparer aux métiers du numérique en intégrant l''intelligence artificielle, les technologies de pointe et l''apprentissage par projets, avec une forte employabilité en Tunisie et à l''international et une passerelle vers le Cycle Ingénieur de l''IIT (accrédité EURO-INF Master). Parcours de spécialisation au sein de la Licence en Informatique (déclinée en quatre parcours de spécialisation), dispensés en français ou en anglais. Électronique numérique, traitement du signal, réseaux industriels, architecture IoT, systèmes embarqués, systèmes temps réel (RTOS), système sur puce (SoC), réseaux sans fil, sécurité IoT, virtualisation & Cloud, Big Data, architectures modernes de l''IA ; compétences en développement de systèmes embarqués, IoT, programmation temps réel, électronique numérique, réseaux de capteurs, Cloud & IoT, IA embarquée et Industrie 4.0. Matières : Électronique numérique, Traitement du signal, Réseaux industriels, Architecture IoT, Systèmes embarqués, Systèmes Temps Réel (RTOS), Système sur Puce (SoC), Réseaux sans fil, Sécurité IoT, Virtualisation & Cloud, Big Data, Architectures modernes de l’IA. Débouchés : Embedded Systems Engineer, IoT Engineer, Firmware Developer, Ingénieur Electronique Embarquée, Automaticien, Ingénieur Industrie 4.0, Edge AI Engineer, Consultant IoT.', true)
ON CONFLICT (program_id, name) DO UPDATE SET description = coalesce(EXCLUDED.description, specialty.description), is_active = true;
UPDATE specialty SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'LIC-INFO') AND name <> ALL(ARRAY['Big Data et Analyse de données', 'Génie Logiciel & Systèmes Intelligents', 'Réseaux et Cybersécurité', 'Systèmes Embarqués et Internet des Objets (IoT)']::text[]);
UPDATE admission_requirement SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'LIC-INFO') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE tuition_fee SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'LIC-INFO') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE payment_plan SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'LIC-INFO') AND status <> 'archived' AND published_by_id IS NULL;
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'LIC-INFO'), 'admission', 'bac_series', 'Baccalauréat Mathématiques, Sciences expérimentales, Informatique, Économie et gestion ou Technique.', ARRAY['Mathématiques', 'Sciences expérimentales', 'Informatique', 'Économie et gestion', 'Technique']::text[],
  NULL, NULL, true, 1, 'published', DATE '2026-09-01', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'LIC-INFO'), '2026-2027', 1, 'tuition', 667, 'TND', 'Étudiants tunisiens. 1re année, à titre indicatif (« / 9 mois » selon la fiche officielle). Majoration annuelle de 5 % à partir de la 2e année. Pour un montant à jour, contacter l''IIT.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'LIC-INFO'), '2026-2027', 1, 'tuition', 189, 'EUR', 'Étudiants internationaux. 1re année, à titre indicatif (« / 9 mois » selon la fiche officielle). Majoration annuelle de 5 % à partir de la 2e année. Pour un montant à jour, contacter l''IIT.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'LIC-INFO'), '2026-2027', NULL, 'registration', 800, 'TND', 'Étudiants tunisiens, en supplément des frais de scolarité.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'LIC-INFO'), '2026-2027', NULL, 'registration', 800, 'EUR', 'Étudiants internationaux, en supplément des frais de scolarité.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
UPDATE curriculum SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'LIC-INFO') AND academic_year = '2026-2027';

-- IIT LIC-MSI -------------------------------------------------------------------------
INSERT INTO program (institution_id, code, name, description, cycle, duration_years, degree, capacity,
                     teaching_languages, career_outcomes, is_active)
SELECT id, 'LIC-MSI', 'Licence en Mécatronique & Systèmes Intelligents',
       'Former aux métiers des systèmes intelligents au cœur de l’Industrie 4.0 en combinant robotique, intelligence artificielle, systèmes embarqués et automatisation. Fondamentaux scientifiques, Informatique & Intelligence Artificielle, Mécatronique & Robotique, Automatisation & Systèmes embarqués, Industrie 4.0, ainsi que stages en entreprise et Projet de Fin d’Études (PFE). Conception de systèmes mécatroniques intelligents, robotique et automatisation industrielle, systèmes embarqués et microcontrôleurs, IA appliquée à l’industrie, vision industrielle/traitement d’images, IoT industriel et Edge Computing, contrôle/commande/régulation, capteurs/actionneurs/IHM, maintenance prédictive et simulation industrielle. Matières au programme : Mathématiques, Physique, Électronique analogique et numérique, Circuits électriques, Matériaux pour l’ingénieur, Algorithmique et programmation Python, Programmation orientée objet, Intelligence Artificielle, Vision industrielle et traitement d’images, Introduction à la robotique, Robotique mobile et drones, Cinématique et dynamique des robots, Systèmes mécatroniques, Microcontrôleurs, Architecture et programmation embarquée, Systèmes temps réel, IoT industriel & Edge Computing, Automatique et régulation, Commande numérique, Fabrication additive (Impression 3D), Simulation industrielle, Maintenance prédictive 4.0, Cybersécurité des systèmes industriels, Développement personnel et professionnel, Entrepreneuriat et innovation, Stages en entreprise, Projet de Fin d’Études (PFE).',
       'bachelor', 3, 'Licence en Mécatronique & Systèmes Intelligents', NULL, ARRAY['fr', 'en']::text[],
       'Mécatronique, robotique, automatisme et contrôle, systèmes embarqués, IoT industriel, vision industrielle, IA appliquée à l’industrie, maintenance 4.0, gestion de projet d’automatisation, conseil en transformation digitale industrielle, R&D, entrepreneuriat ; secteurs : automobile, aéronautique, industrie manufacturière, Smart Factories, énergie, équipements industriels, robotique, bureaux d’études et conseil.', true
FROM institution WHERE code = 'IIT'
ON CONFLICT (institution_id, code) DO UPDATE SET name = EXCLUDED.name, description = EXCLUDED.description,
  cycle = EXCLUDED.cycle, duration_years = EXCLUDED.duration_years, degree = EXCLUDED.degree,
  capacity = NULL, teaching_languages = EXCLUDED.teaching_languages,
  career_outcomes = EXCLUDED.career_outcomes, is_active = true;
UPDATE specialty SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'LIC-MSI');
UPDATE admission_requirement SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'LIC-MSI') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE tuition_fee SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'LIC-MSI') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE payment_plan SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'LIC-MSI') AND status <> 'archived' AND published_by_id IS NULL;
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'LIC-MSI'), 'admission', 'bac_series', 'Baccalauréat scientifique : Mathématiques, Sciences expérimentales, Informatique ou Technique.', ARRAY['Mathématiques', 'Sciences expérimentales', 'Informatique', 'Technique']::text[],
  NULL, NULL, true, 1, 'published', DATE '2026-09-01', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'LIC-MSI'), '2026-2027', 1, 'tuition', 567, 'TND', 'Étudiants tunisiens. 1re année, à titre indicatif (« / 9 mois » selon la fiche officielle). Majoration annuelle de 5 % à partir de la 2e année. Pour un montant à jour, contacter l''IIT.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'LIC-MSI'), '2026-2027', 1, 'tuition', 167, 'EUR', 'Étudiants internationaux. 1re année, à titre indicatif (« / 9 mois » selon la fiche officielle). Majoration annuelle de 5 % à partir de la 2e année. Pour un montant à jour, contacter l''IIT.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'LIC-MSI'), '2026-2027', NULL, 'registration', 800, 'TND', 'Étudiants tunisiens, en supplément des frais de scolarité.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'LIC-MSI'), '2026-2027', NULL, 'registration', 800, 'EUR', 'Étudiants internationaux, en supplément des frais de scolarité.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
UPDATE curriculum SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'LIC-MSI') AND academic_year = '2026-2027';

-- IIT LIC-SEIER -----------------------------------------------------------------------
INSERT INTO program (institution_id, code, name, description, cycle, duration_years, degree, capacity,
                     teaching_languages, career_outcomes, is_active)
SELECT id, 'LIC-SEIER', 'Licence en Systèmes Électriques Intelligents & Énergies Renouvelables (SEIER)',
       'Préparer aux métiers de la transition énergétique en combinant systèmes électriques intelligents, Smart Grids, énergies renouvelables, intelligence artificielle et IoT, avec une approche pratique tournée vers l''employabilité en Tunisie et à l''international. Sciences fondamentales, Énergie et réseaux électriques, Énergies renouvelables, Automatisation et numérique, ainsi que projets tutorés, TP en laboratoire, stage en entreprise et PFE. Matières au programme : Mathématiques, Physique appliquée, Électrotechnique, Électronique de puissance, Réseaux électriques, Smart Grids, Production d’énergie électrique, Distribution et qualité de l’énergie, Énergie solaire photovoltaïque, Énergie éolienne, Stockage de l’énergie, Gestion énergétique, Automatique, Automates programmables industriels (API/PLC), Supervision industrielle (SCADA), Internet des Objets (IoT), Intelligence Artificielle appliquée à l’énergie, Projets tutorés, Travaux pratiques en laboratoire, Stage en entreprise, Projet de fin d’études (PFE).',
       'bachelor', 3, 'Licence en Systèmes Électriques Intelligents & Énergies Renouvelables', NULL, ARRAY['fr', 'en']::text[],
       'Métiers liés aux smart grids, énergies renouvelables, automatisme/contrôle industriel, efficacité énergétique, gestion énergétique et conseil/ingénierie ; secteurs incluant production/distribution d''électricité, énergies renouvelables, industrie manufacturière, automatisation industrielle, bureaux d''études, ESCO, Smart Cities et cabinets de conseil en transition énergétique.', true
FROM institution WHERE code = 'IIT'
ON CONFLICT (institution_id, code) DO UPDATE SET name = EXCLUDED.name, description = EXCLUDED.description,
  cycle = EXCLUDED.cycle, duration_years = EXCLUDED.duration_years, degree = EXCLUDED.degree,
  capacity = NULL, teaching_languages = EXCLUDED.teaching_languages,
  career_outcomes = EXCLUDED.career_outcomes, is_active = true;
UPDATE specialty SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'LIC-SEIER');
UPDATE admission_requirement SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'LIC-SEIER') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE tuition_fee SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'LIC-SEIER') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE payment_plan SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'LIC-SEIER') AND status <> 'archived' AND published_by_id IS NULL;
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'LIC-SEIER'), 'admission', 'bac_series', 'Baccalauréat scientifique : Mathématiques, Sciences expérimentales, Informatique ou Technique.', ARRAY['Mathématiques', 'Sciences expérimentales', 'Informatique', 'Technique']::text[],
  NULL, NULL, true, 1, 'published', DATE '2026-09-01', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'LIC-SEIER'), '2026-2027', 1, 'tuition', 567, 'TND', 'Étudiants tunisiens. 1re année, à titre indicatif (« / 9 mois » selon la fiche officielle). Majoration annuelle de 5 % à partir de la 2e année. Pour un montant à jour, contacter l''IIT.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'LIC-SEIER'), '2026-2027', 1, 'tuition', 167, 'EUR', 'Étudiants internationaux. 1re année, à titre indicatif (« / 9 mois » selon la fiche officielle). Majoration annuelle de 5 % à partir de la 2e année. Pour un montant à jour, contacter l''IIT.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'LIC-SEIER'), '2026-2027', NULL, 'registration', 800, 'TND', 'Étudiants tunisiens, en supplément des frais de scolarité.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'LIC-SEIER'), '2026-2027', NULL, 'registration', 800, 'EUR', 'Étudiants internationaux, en supplément des frais de scolarité.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
UPDATE curriculum SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'LIC-SEIER') AND academic_year = '2026-2027';

-- IIT MS-IND40 ------------------------------------------------------------------------
INSERT INTO program (institution_id, code, name, description, cycle, duration_years, degree, capacity,
                     teaching_languages, career_outcomes, is_active)
SELECT id, 'MS-IND40', 'Mastère Industries 4.0',
       'Former des experts en informatique et nouvelles technologies capables de mener des projets à l''état de l''art et de relever les défis de l''usine du futur (Industrie 4.0 : IoT, systèmes cyber-physiques, réalité virtuelle et augmentée, cloud computing, Big Data et informatique cognitive).',
       'master', 2, 'Mastère Industries 4.0', NULL, ARRAY['fr']::text[],
       'Responsable de la transformation digitale, Expert en sécurité des systèmes d''information, Designer industriel, Conducteur d''installation automatisée en fabrication mécanique, Conducteur d''installation robotisée, Facilitateur de FabLab (laboratoire de fabrication numérique), Développeur logiciel de réalité augmentée, Développeur de logiciel de simulation optique et réalité virtuelle.', true
FROM institution WHERE code = 'IIT'
ON CONFLICT (institution_id, code) DO UPDATE SET name = EXCLUDED.name, description = EXCLUDED.description,
  cycle = EXCLUDED.cycle, duration_years = EXCLUDED.duration_years, degree = EXCLUDED.degree,
  capacity = NULL, teaching_languages = EXCLUDED.teaching_languages,
  career_outcomes = EXCLUDED.career_outcomes, is_active = true;
UPDATE specialty SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'MS-IND40');
UPDATE admission_requirement SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'MS-IND40') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE tuition_fee SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'MS-IND40') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE payment_plan SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'MS-IND40') AND status <> 'archived' AND published_by_id IS NULL;
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'MS-IND40'), 'prerequisite', 'prior_diploma', 'Être titulaire d''une Licence (spécialités acceptées à confirmer auprès de l''IIT).', NULL,
  NULL, NULL, true, 1, 'published', DATE '2026-09-01', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'MS-IND40'), '2026-2027', 1, 'tuition', 556, 'TND', 'Étudiants tunisiens. 1re année, à titre indicatif (« / 9 mois » selon la fiche officielle). Majoration annuelle de 5 % à partir de la 2e année. Pour un montant à jour, contacter l''IIT.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'MS-IND40'), '2026-2027', 1, 'tuition', 234, 'EUR', 'Étudiants internationaux. 1re année, à titre indicatif (« / 9 mois » selon la fiche officielle). Majoration annuelle de 5 % à partir de la 2e année. Pour un montant à jour, contacter l''IIT.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'MS-IND40'), '2026-2027', NULL, 'registration', 800, 'TND', 'Étudiants tunisiens, en supplément des frais de scolarité.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
INSERT INTO tuition_fee (program_id, academic_year, study_year, fee_type, amount, currency, description,
  status, valid_from, valid_until, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'MS-IND40'), '2026-2027', NULL, 'registration', 800, 'EUR', 'Étudiants internationaux, en supplément des frais de scolarité.',
  'published', DATE '2026-09-01', DATE '2027-08-31', now());
UPDATE curriculum SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'IIT' AND p.code = 'MS-IND40') AND academic_year = '2026-2027';

-- ISB BBA -----------------------------------------------------------------------------
INSERT INTO program (institution_id, code, name, description, cycle, duration_years, degree, capacity,
                     teaching_languages, career_outcomes, is_active)
SELECT id, 'BBA', 'Bachelor in Business Administration',
       'The Bachelor in Business Administration (BBA) offered by ISB in Sfax combines theoretical foundations with practical skills to prepare students for local and international management careers. The curriculum integrates digital technologies, online learning, and industry-tailored training across five core areas: Accounting and finance ; Marketing and market analysis ; Information systems management ; Business engineering and risk management ; Entrepreneurship and e-business',
       'bachelor', 3, 'Bachelor in Business Administration', NULL, ARRAY['en']::text[],
       'Graduates are prepared for roles in private or public companies, consulting firms, or independent entrepreneurship, both locally and internationally.', true
FROM institution WHERE code = 'ISB'
ON CONFLICT (institution_id, code) DO UPDATE SET name = EXCLUDED.name, description = EXCLUDED.description,
  cycle = EXCLUDED.cycle, duration_years = EXCLUDED.duration_years, degree = EXCLUDED.degree,
  capacity = NULL, teaching_languages = EXCLUDED.teaching_languages,
  career_outcomes = EXCLUDED.career_outcomes, is_active = true;
UPDATE specialty SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'BBA');
UPDATE admission_requirement SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'BBA') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE tuition_fee SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'BBA') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE payment_plan SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'BBA') AND status <> 'archived' AND published_by_id IS NULL;
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'BBA'), 'admission', 'bac_series', 'Baccalauréat (toutes sections).', ARRAY['Mathématiques', 'Sciences expérimentales', 'Technique', 'Informatique', 'Économie et gestion', 'Lettres', 'Sport']::text[],
  NULL, NULL, true, 1, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'BBA'), 'admission', 'skill', 'Bons résultats en anglais et en mathématiques au baccalauréat, avec une bonne maîtrise de ces deux matières.', NULL,
  NULL, NULL, true, 2, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'BBA'), 'admission', 'entrance_exam', 'Dossier examiné et validé par la commission d''admission du premier cycle.', NULL,
  NULL, NULL, true, 3, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'BBA'), 'admission', 'other', 'Date limite d''inscription : 15 septembre ; rentrée en septembre.', NULL,
  NULL, NULL, true, 4, 'published', DATE '2026-09-01', now());
UPDATE curriculum SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'BBA') AND academic_year = '2026-2027';
INSERT INTO subject (code, name) VALUES ('BBA-001', 'Principles of Management I') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-002', 'Financial Accounting I') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-003', 'Microeconomics') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-004', 'Mathematics I') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-005', 'Introduction to Law') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-006', 'Financial Mathematics') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-007', 'Professional French I') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-008', 'Study Skills') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-009', 'Digital Skills I') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-010', 'Principles of Management 2') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-011', 'Financial Accounting 2') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-012', 'Mathematics 2') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-013', 'Descriptive Statistics and Probability') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-014', 'Macroeconomics') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-015', 'Business Law') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-016', 'English') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-017', 'Computer Science II') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-018', 'Fundamentals of Management') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-019', 'Managerial Accounting') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-020', 'Fundamentals of Marketing') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-021', 'Practical Activities') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-022', 'Personal Development Planning') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-023', 'Taxation') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-024', 'Inductive Statistics') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-025', 'Fundamentals of HRM') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-026', 'Financial Diagnosis') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-027', 'Production Management') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-028', 'Methodology of Elaboration of an Internship Report') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-029', 'Professional Integration') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-030', 'Operations Research') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-031', 'Business Economics') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-032', 'Theory of Organizations') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-033', 'Quantitative and Qualitative Analysis') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-034', 'Project Management') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-035', 'Quality Management and Certification') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-036', 'Internship Defense') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-037', 'Leadership and Direction Skills') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-038', 'Knowledge Management') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-039', 'Work Law') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-040', 'Innovation Management and Entrepreneurship') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-041', 'Management of Digital Transformation and MIS') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-042', 'Strategic Management') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-043', 'Management Control') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-044', 'Project') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-045', 'Management Software Packages') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-046', 'Internationalization Strategy') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBA-047', 'Business Strategy Games') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO curriculum (program_id, specialty_id, academic_year, version, description, is_active)
SELECT (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'BBA'), NULL, '2026-2027',
  coalesce((SELECT max(version) FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'BBA')
            AND specialty_id IS NOT DISTINCT FROM NULL AND academic_year = '2026-2027'), 0) + 1,
  'Tronc commun — plan d''études officiel ISB (base de connaissances)', true;
INSERT INTO curriculum_subject (curriculum_id, subject_id, study_year, semester, credits, is_mandatory)
SELECT (SELECT id FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'BBA') AND specialty_id IS NOT DISTINCT FROM NULL AND academic_year = '2026-2027' AND is_active), s.id, v.y, v.sem, v.cr::smallint, v.mand FROM (VALUES
  ('BBA-001', 1, 1, NULL, true),
  ('BBA-002', 1, 1, NULL, true),
  ('BBA-003', 1, 1, NULL, true),
  ('BBA-004', 1, 1, NULL, true),
  ('BBA-005', 1, 1, NULL, true),
  ('BBA-006', 1, 1, NULL, true),
  ('BBA-007', 1, 1, NULL, true),
  ('BBA-008', 1, 1, NULL, true),
  ('BBA-009', 1, 1, NULL, true),
  ('BBA-010', 1, 2, NULL, true),
  ('BBA-011', 1, 2, NULL, true),
  ('BBA-012', 1, 2, NULL, true),
  ('BBA-013', 1, 2, NULL, true),
  ('BBA-014', 1, 2, NULL, true),
  ('BBA-015', 1, 2, NULL, true),
  ('BBA-016', 1, 2, NULL, true),
  ('BBA-017', 1, 2, NULL, true),
  ('BBA-018', 2, 3, NULL, true),
  ('BBA-019', 2, 3, NULL, true),
  ('BBA-020', 2, 3, NULL, true),
  ('BBA-021', 2, 3, NULL, true),
  ('BBA-016', 2, 3, NULL, true),
  ('BBA-022', 2, 3, NULL, true),
  ('BBA-023', 2, 3, NULL, true),
  ('BBA-024', 2, 3, NULL, true),
  ('BBA-025', 2, 4, NULL, true),
  ('BBA-026', 2, 4, NULL, true),
  ('BBA-027', 2, 4, NULL, true),
  ('BBA-028', 2, 4, NULL, true),
  ('BBA-016', 2, 4, NULL, true),
  ('BBA-029', 2, 4, NULL, true),
  ('BBA-030', 2, 4, NULL, true),
  ('BBA-031', 2, 4, NULL, true),
  ('BBA-032', 3, 5, NULL, true),
  ('BBA-033', 3, 5, NULL, true),
  ('BBA-034', 3, 5, NULL, true),
  ('BBA-035', 3, 5, NULL, true),
  ('BBA-036', 3, 5, NULL, true),
  ('BBA-016', 3, 5, NULL, true),
  ('BBA-037', 3, 5, NULL, true),
  ('BBA-038', 3, 5, NULL, true),
  ('BBA-039', 3, 5, NULL, true),
  ('BBA-040', 3, 6, NULL, true),
  ('BBA-041', 3, 6, NULL, true),
  ('BBA-042', 3, 6, NULL, true),
  ('BBA-043', 3, 6, NULL, true),
  ('BBA-044', 3, 6, NULL, true),
  ('BBA-016', 3, 6, NULL, true),
  ('BBA-045', 3, 6, NULL, true),
  ('BBA-046', 3, 6, NULL, true),
  ('BBA-047', 3, 6, NULL, true)
) v(code, y, sem, cr, mand) JOIN subject s ON s.code = v.code;

-- ISB BBI -----------------------------------------------------------------------------
INSERT INTO program (institution_id, code, name, description, cycle, duration_years, degree, capacity,
                     teaching_languages, career_outcomes, is_active)
SELECT id, 'BBI', 'Bachelor in Business Intelligence',
       'The bilingual Bachelor (License) in Business Intelligence at ISB in Sfax combines data analytics, artificial intelligence, programming, and management to prepare students to turn data into actionable business decisions. Data Analysis & Visualization: Covers data analysis, data mining, data warehousing, and visualization to transform raw data into strategic insights. Artificial Intelligence & Smart Solutions: Includes foundational AI and generative AI training to design intelligent solutions for organizational challenges. Bilingual & Hybrid Learning Experience: Combines English and French instruction at the intersection of technology, programming, and business management. Built-In Industry Certifications: PCEP – Python ; NVIDIA – Generative AI ; PL-300 – Power BI',
       'bachelor', 3, 'Bachelor in Business Intelligence', NULL, ARRAY['en', 'fr']::text[],
       'Graduates can work locally or internationally in private or public companies, agencies, consulting firms, or launch their own businesses.', true
FROM institution WHERE code = 'ISB'
ON CONFLICT (institution_id, code) DO UPDATE SET name = EXCLUDED.name, description = EXCLUDED.description,
  cycle = EXCLUDED.cycle, duration_years = EXCLUDED.duration_years, degree = EXCLUDED.degree,
  capacity = NULL, teaching_languages = EXCLUDED.teaching_languages,
  career_outcomes = EXCLUDED.career_outcomes, is_active = true;
UPDATE specialty SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'BBI');
UPDATE admission_requirement SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'BBI') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE tuition_fee SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'BBI') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE payment_plan SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'BBI') AND status <> 'archived' AND published_by_id IS NULL;
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'BBI'), 'admission', 'bac_series', 'Baccalauréat (toutes sections).', ARRAY['Mathématiques', 'Sciences expérimentales', 'Technique', 'Informatique', 'Économie et gestion', 'Lettres', 'Sport']::text[],
  NULL, NULL, true, 1, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'BBI'), 'admission', 'skill', 'Bons résultats en anglais et en mathématiques au baccalauréat, avec un bon niveau dans ces deux matières.', NULL,
  NULL, NULL, true, 2, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'BBI'), 'admission', 'entrance_exam', 'Dossier examiné et validé par la commission d''admission du premier cycle.', NULL,
  NULL, NULL, true, 3, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'BBI'), 'admission', 'other', 'Date limite d''inscription : 15 septembre ; rentrée en septembre.', NULL,
  NULL, NULL, true, 4, 'published', DATE '2026-09-01', now());
UPDATE curriculum SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'BBI') AND academic_year = '2026-2027';
INSERT INTO subject (code, name) VALUES ('BBI-001', 'Algorithms and Data Structures 1') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-002', 'Logical Systems and Computer Architecture') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-003', 'Operating Systems') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-004', 'Analysis') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-005', 'Statistics and Probability') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-006', 'Principles of Management') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-007', 'General Accounting') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-008', 'Professional French 1') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-009', 'Study at the University') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-010', 'Entrepreneurship (Key) 1') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-011', 'Preparation for the Python Certification') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-012', 'Collaborative Work') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-013', 'Algorithms and Data Structures 2') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-014', 'Network Fundamentals') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-015', 'Introduction to Information Systems') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-016', 'Algebra') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-017', 'Mathematical Logic') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-018', 'Financial Management') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-019', 'Accounting Information Systems') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-020', 'Learning to Learn') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-021', 'Professional French 2') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-022', 'English 1') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-023', 'Problem-Solving Strategies') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-024', 'Event-Driven Programming C#') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-025', 'Object-Oriented Programming') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-026', 'Web Programming 1') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-027', 'Databases') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-028', 'Object-Oriented Information System Design (UML)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-029', 'Inferential Statistics') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-030', 'Fundamentals of Artificial Intelligence') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-031', 'Digital Marketing') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-032', 'Digital Economy') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-033', 'Professional French 3') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-034', 'English 2') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-035', 'Personalized Professional Project') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-036', 'Software Project Management') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-037', 'IoT') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-038', 'Data Analysis and Mining') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-039', 'Web Programming 2') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-040', 'Graph Theory and Operations Research') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-041', 'Software Engineering Workshop') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-042', 'Software Architecture') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-043', 'Multidimensional Modeling and Data Warehouses') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-044', 'DBMS') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-045', 'Personal and Professional Skills Development') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-046', 'Digital 1') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-047', 'Preparation for the Generative AI Certification (NVIDIA)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-048', 'Computer Networks') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-049', 'Fundamentals of Decision Theory') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-050', 'Forecasting Techniques') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-051', 'Introduction to Big Data and Cloud') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-052', 'Mobile Development') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-053', 'Fundamentals of IT Security') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-054', 'Information Technology Management (ERP)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-055', 'Advanced BI Programming Languages') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-056', 'Dashboard and Scoring Design') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-057', 'Preparation for Professional Life and Personal Branding') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-058', 'Digital 2') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-059', 'Blockchain') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-060', 'Preparation for the PL-300 Certification') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('BBI-061', 'Methodology Seminars') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO curriculum (program_id, specialty_id, academic_year, version, description, is_active)
SELECT (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'BBI'), NULL, '2026-2027',
  coalesce((SELECT max(version) FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'BBI')
            AND specialty_id IS NOT DISTINCT FROM NULL AND academic_year = '2026-2027'), 0) + 1,
  'Tronc commun — plan d''études officiel ISB (base de connaissances)', true;
INSERT INTO curriculum_subject (curriculum_id, subject_id, study_year, semester, credits, is_mandatory)
SELECT (SELECT id FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'BBI') AND specialty_id IS NOT DISTINCT FROM NULL AND academic_year = '2026-2027' AND is_active), s.id, v.y, v.sem, v.cr::smallint, v.mand FROM (VALUES
  ('BBI-001', 1, 1, NULL, true),
  ('BBI-002', 1, 1, NULL, true),
  ('BBI-003', 1, 1, NULL, true),
  ('BBI-004', 1, 1, NULL, true),
  ('BBI-005', 1, 1, NULL, true),
  ('BBI-006', 1, 1, NULL, true),
  ('BBI-007', 1, 1, NULL, true),
  ('BBI-008', 1, 1, NULL, true),
  ('BBI-009', 1, 1, NULL, true),
  ('BBI-010', 1, 1, NULL, true),
  ('BBI-011', 1, 1, NULL, true),
  ('BBI-012', 1, 1, NULL, true),
  ('BBI-013', 1, 2, NULL, true),
  ('BBI-014', 1, 2, NULL, true),
  ('BBI-015', 1, 2, NULL, true),
  ('BBI-016', 1, 2, NULL, true),
  ('BBI-017', 1, 2, NULL, true),
  ('BBI-018', 1, 2, NULL, true),
  ('BBI-019', 1, 2, NULL, true),
  ('BBI-020', 1, 2, NULL, true),
  ('BBI-021', 1, 2, NULL, true),
  ('BBI-022', 1, 2, NULL, true),
  ('BBI-023', 1, 2, NULL, true),
  ('BBI-024', 1, 2, NULL, true),
  ('BBI-025', 2, 3, NULL, true),
  ('BBI-026', 2, 3, NULL, true),
  ('BBI-027', 2, 3, NULL, true),
  ('BBI-028', 2, 3, NULL, true),
  ('BBI-029', 2, 3, NULL, true),
  ('BBI-030', 2, 3, NULL, true),
  ('BBI-031', 2, 3, NULL, true),
  ('BBI-032', 2, 3, NULL, true),
  ('BBI-033', 2, 3, NULL, true),
  ('BBI-034', 2, 3, NULL, true),
  ('BBI-035', 2, 3, NULL, true),
  ('BBI-036', 2, 3, NULL, true),
  ('BBI-037', 2, 3, NULL, true),
  ('BBI-038', 2, 4, NULL, true),
  ('BBI-039', 2, 4, NULL, true),
  ('BBI-040', 2, 4, NULL, true),
  ('BBI-041', 2, 4, NULL, true),
  ('BBI-042', 2, 4, NULL, true),
  ('BBI-043', 2, 4, NULL, true),
  ('BBI-044', 2, 4, NULL, true),
  ('BBI-045', 2, 4, NULL, true),
  ('BBI-034', 2, 4, NULL, true),
  ('BBI-046', 2, 4, NULL, true),
  ('BBI-047', 2, 4, NULL, true),
  ('BBI-048', 2, 4, NULL, true),
  ('BBI-049', 3, 5, NULL, true),
  ('BBI-050', 3, 5, NULL, true),
  ('BBI-051', 3, 5, NULL, true),
  ('BBI-052', 3, 5, NULL, true),
  ('BBI-053', 3, 5, NULL, true),
  ('BBI-054', 3, 5, NULL, true),
  ('BBI-055', 3, 5, NULL, true),
  ('BBI-056', 3, 5, NULL, true),
  ('BBI-057', 3, 5, NULL, true),
  ('BBI-058', 3, 5, NULL, true),
  ('BBI-059', 3, 5, NULL, true),
  ('BBI-060', 3, 5, NULL, true),
  ('BBI-061', 3, 6, NULL, true)
) v(code, y, sem, cr, mand) JOIN subject s ON s.code = v.code;

-- ISB LIC-ECO -------------------------------------------------------------------------
INSERT INTO program (institution_id, code, name, description, cycle, duration_years, degree, capacity,
                     teaching_languages, career_outcomes, is_active)
SELECT id, 'LIC-ECO', 'Licence en Sciences Économiques : Business Economics',
       'The Licence en Sciences Économiques (parcours Business Economics) at ISB Sfax combines economic analysis, corporate strategy, and an international outlook. Taught in French, the program prepares students to understand how organizations adapt their strategies to shifting economic and market conditions. Understanding Economic Transformations: Covers globalization and international trade, innovation and its effects on companies, and ecological and digital transitions. Connecting Economics to Corporate Strategy: Explores competition, investments, organizational development, and business decision-making. Developing Analytical Skills: Helps students interpret economic data, link theory with real-world business issues, and evaluate how economic changes impact company choices. International Perspective: Connects local business realities with global dynamics and supports international certifications and academic pathways.',
       'bachelor', 3, 'Licence en Sciences Économiques', NULL, ARRAY['fr']::text[],
       'Graduates can pursue research or professional Master''s degrees in Tunisia or abroad, or enter business, consulting, public/private organizations, and entrepreneurship.', true
FROM institution WHERE code = 'ISB'
ON CONFLICT (institution_id, code) DO UPDATE SET name = EXCLUDED.name, description = EXCLUDED.description,
  cycle = EXCLUDED.cycle, duration_years = EXCLUDED.duration_years, degree = EXCLUDED.degree,
  capacity = NULL, teaching_languages = EXCLUDED.teaching_languages,
  career_outcomes = EXCLUDED.career_outcomes, is_active = true;
UPDATE specialty SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-ECO');
UPDATE admission_requirement SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-ECO') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE tuition_fee SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-ECO') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE payment_plan SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-ECO') AND status <> 'archived' AND published_by_id IS NULL;
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-ECO'), 'admission', 'bac_series', 'Baccalauréat Économie et gestion, Mathématiques ou Sciences expérimentales.', ARRAY['Économie et gestion', 'Mathématiques', 'Sciences expérimentales']::text[],
  NULL, NULL, true, 1, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-ECO'), 'admission', 'other', 'Date limite d''inscription : 15 septembre.', NULL,
  NULL, NULL, true, 2, 'published', DATE '2026-09-01', now());
UPDATE curriculum SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-ECO') AND academic_year = '2026-2027';
INSERT INTO subject (code, name) VALUES ('LIC-ECO-001', 'Principes d''économie') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-002', 'Principes de gestion') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-003', 'Comptabilité financière 1') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-004', 'Analyse') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-005', 'Statistique descriptive et Probabilités') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-006', 'Anglais 1') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-007', 'Français 1') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-008', 'Introduction à l''informatique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-009', 'Microéconomie 1') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-010', 'Macroéconomie 1') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-011', 'Comptabilité financière 2') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-012', 'Algèbre') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-013', 'Principes de droit') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-014', 'Anglais 2') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-015', 'Français 2') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-016', 'Certificat en Informatique et Internet (C2I)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-017', 'Microéconomie 2') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-018', 'Macroéconomie 2') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-019', 'Histoire des faits et de la pensée économique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-020', 'Conférences carrières') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-021', 'Les métiers de l''économiste') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-022', 'Anglais 3') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-023', 'Français 3') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-024', 'Culture entrepreneuriale') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-025', 'Stratégies compétitives des entreprises') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-026', 'Logistique industrielle') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-027', 'Economie internationale') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-028', 'Economie industrielle') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-029', 'Economie monétaire') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-030', 'Statistique inférentielle') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-031', 'Communication skills') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-032', 'Méthodologie de préparation de PFE') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-033', 'Anglais 4') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-034', 'Business model') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-035', 'Analyse des données') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-036', 'Stratégies d''investissement sur les marchés financiers') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-037', 'Initiation à l''économétrie') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-038', 'Economie des connaissances') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-039', 'Intelligence économique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-040', 'Innovation et compétitivité') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-041', 'Soutenance du rapport de stage') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-042', 'Gestion de carrière et technique de recherche d''emploi') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-043', 'Business English') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-044', 'Développement personnel') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-045', 'Gestion des risques') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-046', 'Franchise') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-047', 'Enquête et sondage') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-048', 'Stratégies et politique économiques') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-049', 'Microéconomie 3') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-050', 'Projet de Fin d''Etudes') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-051', 'Analyse et évaluation des projets') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-052', 'Economie des affaires') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-ECO-053', 'Veille commerciale et technologique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO curriculum (program_id, specialty_id, academic_year, version, description, is_active)
SELECT (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-ECO'), NULL, '2026-2027',
  coalesce((SELECT max(version) FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-ECO')
            AND specialty_id IS NOT DISTINCT FROM NULL AND academic_year = '2026-2027'), 0) + 1,
  'Tronc commun — plan d''études officiel ISB (base de connaissances)', true;
INSERT INTO curriculum_subject (curriculum_id, subject_id, study_year, semester, credits, is_mandatory)
SELECT (SELECT id FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-ECO') AND specialty_id IS NOT DISTINCT FROM NULL AND academic_year = '2026-2027' AND is_active), s.id, v.y, v.sem, v.cr::smallint, v.mand FROM (VALUES
  ('LIC-ECO-001', 1, 1, NULL, true),
  ('LIC-ECO-002', 1, 1, NULL, true),
  ('LIC-ECO-003', 1, 1, NULL, true),
  ('LIC-ECO-004', 1, 1, NULL, true),
  ('LIC-ECO-005', 1, 1, NULL, true),
  ('LIC-ECO-006', 1, 1, NULL, true),
  ('LIC-ECO-007', 1, 1, NULL, true),
  ('LIC-ECO-008', 1, 1, NULL, true),
  ('LIC-ECO-009', 1, 2, NULL, true),
  ('LIC-ECO-010', 1, 2, NULL, true),
  ('LIC-ECO-011', 1, 2, NULL, true),
  ('LIC-ECO-012', 1, 2, NULL, true),
  ('LIC-ECO-013', 1, 2, NULL, true),
  ('LIC-ECO-014', 1, 2, NULL, true),
  ('LIC-ECO-015', 1, 2, NULL, true),
  ('LIC-ECO-016', 1, 2, NULL, true),
  ('LIC-ECO-017', 2, 3, NULL, true),
  ('LIC-ECO-018', 2, 3, NULL, true),
  ('LIC-ECO-019', 2, 3, NULL, true),
  ('LIC-ECO-020', 2, 3, NULL, true),
  ('LIC-ECO-021', 2, 3, NULL, true),
  ('LIC-ECO-022', 2, 3, NULL, true),
  ('LIC-ECO-023', 2, 3, NULL, true),
  ('LIC-ECO-024', 2, 3, NULL, true),
  ('LIC-ECO-025', 2, 3, NULL, true),
  ('LIC-ECO-026', 2, 3, NULL, true),
  ('LIC-ECO-027', 2, 4, NULL, true),
  ('LIC-ECO-028', 2, 4, NULL, true),
  ('LIC-ECO-029', 2, 4, NULL, true),
  ('LIC-ECO-030', 2, 4, NULL, true),
  ('LIC-ECO-031', 2, 4, NULL, true),
  ('LIC-ECO-032', 2, 4, NULL, true),
  ('LIC-ECO-033', 2, 4, NULL, true),
  ('LIC-ECO-034', 2, 4, NULL, true),
  ('LIC-ECO-035', 2, 4, NULL, true),
  ('LIC-ECO-036', 2, 4, NULL, true),
  ('LIC-ECO-037', 3, 5, NULL, true),
  ('LIC-ECO-038', 3, 5, NULL, true),
  ('LIC-ECO-039', 3, 5, NULL, true),
  ('LIC-ECO-040', 3, 5, NULL, true),
  ('LIC-ECO-041', 3, 5, NULL, true),
  ('LIC-ECO-042', 3, 5, NULL, true),
  ('LIC-ECO-043', 3, 5, NULL, true),
  ('LIC-ECO-044', 3, 5, NULL, true),
  ('LIC-ECO-045', 3, 5, NULL, true),
  ('LIC-ECO-046', 3, 5, NULL, true),
  ('LIC-ECO-047', 3, 6, NULL, true),
  ('LIC-ECO-048', 3, 6, NULL, true),
  ('LIC-ECO-049', 3, 6, NULL, true),
  ('LIC-ECO-050', 3, 6, NULL, true),
  ('LIC-ECO-043', 3, 6, NULL, true),
  ('LIC-ECO-051', 3, 6, NULL, true),
  ('LIC-ECO-052', 3, 6, NULL, true),
  ('LIC-ECO-053', 3, 6, NULL, true)
) v(code, y, sem, cr, mand) JOIN subject s ON s.code = v.code;

-- ISB LIC-DA --------------------------------------------------------------------------
INSERT INTO program (institution_id, code, name, description, cycle, duration_years, degree, capacity,
                     teaching_languages, career_outcomes, is_active)
SELECT id, 'LIC-DA', 'Licence Nationale en Droit des Affaires',
       'The National License in Business Law (Licence Nationale en Droit des Affaires) at ISB Sfax prepares students to understand the legal challenges facing businesses in Tunisia and internationally. Taught in French, the program covers commercial law, tax law, banking law, and corporate law while connecting legal rules to economic and management principles. Understanding Corporate Legal Rules: Helps students understand rules applicable to business activities, analyze legal situations, propose appropriate solutions, and follow changes in the law and their effects on businesses. Core Business Law Skills: Understand commercial, tax, banking, and corporate law ; Understand economic mechanisms and management principles ; Draft legal documents and advise companies ; Analyze and resolve legal problems ; Communicate in a clear and structured manner ; Practice-Oriented Teaching Methods: Combines practical case studies to apply business law knowledge, thematic workshops with professionals, and internships that immerse students in real-world legal practice. Opening onto International Law & Certifications: Introduces foreign legal systems to highlight differences between legal practices, builds legal English vocabulary, and offers preparation for international certifications such as TOLES.',
       'bachelor', 3, 'Licence Nationale en Droit des Affaires', NULL, ARRAY['fr']::text[],
       'Provides a foundation for corporate legal careers, with specific roles potentially requiring further studies, additional training, or passing a competitive examination (concours): Business lawyer (Avocat d''affaires), bailiff (Huissier), notary (Notaire), magistrate (Magistrat) — depending on entry requirements and competitive exams ; Corporate lawyer (Juriste d''entreprise), tax specialist (Fiscaliste), legal advisor (Conseiller juridique), legal assistant (Assistant juridique), judicial administrator (Administrateur judiciaire) ; Associate in a law firm, expert firm, or consulting firm ; Legal framework / officer in a bank, insurance company, or public sector ; Labor inspector (Inspecteur du travail), public service advisor (Conseiller des services publics - ENA), foreign affairs advisor (Conseiller des affaires étrangères)', true
FROM institution WHERE code = 'ISB'
ON CONFLICT (institution_id, code) DO UPDATE SET name = EXCLUDED.name, description = EXCLUDED.description,
  cycle = EXCLUDED.cycle, duration_years = EXCLUDED.duration_years, degree = EXCLUDED.degree,
  capacity = NULL, teaching_languages = EXCLUDED.teaching_languages,
  career_outcomes = EXCLUDED.career_outcomes, is_active = true;
UPDATE specialty SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-DA');
UPDATE admission_requirement SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-DA') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE tuition_fee SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-DA') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE payment_plan SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-DA') AND status <> 'archived' AND published_by_id IS NULL;
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-DA'), 'admission', 'bac_series', 'Baccalauréat (toutes sections).', ARRAY['Mathématiques', 'Sciences expérimentales', 'Technique', 'Informatique', 'Économie et gestion', 'Lettres', 'Sport']::text[],
  NULL, NULL, true, 1, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-DA'), 'admission', 'document', 'Pièces du dossier et étapes d''inscription : auprès du service des admissions de l''ISB ou en ligne sur www.isb.tn.', NULL,
  NULL, NULL, true, 2, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-DA'), 'admission', 'other', 'Date limite d''inscription : 15 septembre.', NULL,
  NULL, NULL, true, 3, 'published', DATE '2026-09-01', now());
UPDATE curriculum SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-DA') AND academic_year = '2026-2027';
INSERT INTO subject (code, name) VALUES ('LIC-DA-001', 'Constitutional Law: General Theory (Droit constitutionnel : Théorie générale)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DA-002', 'Introduction to the Study of Objective Law (Introduction à l''étude du droit objectif)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DA-003', 'General Theory of Subjective Rights (Théorie générale du droit subjectif)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DA-004', 'French Legal (Français juridique)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DA-005', 'Legal English (Anglais juridique)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DA-006', 'Computer Science (Informatique)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DA-007', 'Legal Methodology (Méthodologie juridique)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DA-008', 'Human Rights (Droits de l''homme)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DA-009', 'Introduction to Muslim Law (Introduction au droit musulman)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DA-010', 'Constitutional Law: Political Systems (Droit constitutionnel : systèmes politiques)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DA-011', 'Administrative Organization (Organisation administrative)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DA-012', 'Property Law (Droit des biens)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DA-013', 'Political Sociology (Sociologie politique)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DA-014', 'General Criminal Law (Droit pénal général)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DA-015', 'Judicial Organization in Tunisia (Organisation juridictionnelle en Tunisie)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DA-016', 'Public Finances (Finances publiques)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DA-017', 'Administrative Activity (Activité administrative)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DA-018', 'General Theory of Obligations: The Contract (Théorie générale de l''obligation : le contrat)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DA-019', 'Sustainable Development Law (Droit du développement durable)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DA-020', 'Commercial Law (Droit commercial)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DA-021', 'Criminal Proceedings (Procédure pénale)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DA-022', 'Administrative Litigation (Contentieux administratif)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DA-023', 'General Theory of Obligation: Liability (Théorie générale de l''obligation : la responsabilité)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DA-024', 'Family Law (Droit de la famille)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DA-025', 'Parliamentary Law (Droit parlementaire)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DA-026', 'Civil Procedure (Procédure civile)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DA-027', 'Introduction to General Accounting (Introduction à la comptabilité générale)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DA-028', 'Special Criminal Law (Droit pénal spécial)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DA-029', 'Labor Law (Droit du travail)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DA-030', 'International Business Law (Droit international des affaires)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DA-031', 'Commercial Contracts (Contrats commerciaux)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DA-032', 'Introduction to Banking Law (Introduction au droit bancaire)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DA-033', 'Starting a Business (Création d''entreprise)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DA-034', 'Corporate Law (Droit des sociétés)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DA-035', 'Insolvency Law (Droit des procédures collectives)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DA-036', 'Law of Negotiable Instruments and Payment Instruments (Droit des effets de commerce et des instruments de paiement)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DA-037', 'Communication Techniques and Personal Development (Techniques de communication et développement personnel)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DA-038', 'Financial Markets Law (Droit des marchés financiers)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DA-039', 'Intellectual Property Law (Droit de la propriété intellectuelle)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DA-040', 'Corporate Taxation (Fiscalité de l''entreprise)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO curriculum (program_id, specialty_id, academic_year, version, description, is_active)
SELECT (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-DA'), NULL, '2026-2027',
  coalesce((SELECT max(version) FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-DA')
            AND specialty_id IS NOT DISTINCT FROM NULL AND academic_year = '2026-2027'), 0) + 1,
  'Tronc commun — plan d''études officiel ISB (base de connaissances)', true;
INSERT INTO curriculum_subject (curriculum_id, subject_id, study_year, semester, credits, is_mandatory)
SELECT (SELECT id FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-DA') AND specialty_id IS NOT DISTINCT FROM NULL AND academic_year = '2026-2027' AND is_active), s.id, v.y, v.sem, v.cr::smallint, v.mand FROM (VALUES
  ('LIC-DA-001', 1, 1, NULL, true),
  ('LIC-DA-002', 1, 1, NULL, true),
  ('LIC-DA-003', 1, 1, NULL, true),
  ('LIC-DA-004', 1, 1, NULL, true),
  ('LIC-DA-005', 1, 1, NULL, true),
  ('LIC-DA-006', 1, 1, NULL, true),
  ('LIC-DA-007', 1, 1, NULL, true),
  ('LIC-DA-008', 1, 1, NULL, true),
  ('LIC-DA-009', 1, 1, NULL, true),
  ('LIC-DA-010', 1, 2, NULL, true),
  ('LIC-DA-011', 1, 2, NULL, true),
  ('LIC-DA-012', 1, 2, NULL, true),
  ('LIC-DA-004', 1, 2, NULL, true),
  ('LIC-DA-005', 1, 2, NULL, true),
  ('LIC-DA-006', 1, 2, NULL, true),
  ('LIC-DA-013', 1, 2, NULL, true),
  ('LIC-DA-014', 1, 2, NULL, true),
  ('LIC-DA-015', 1, 2, NULL, true),
  ('LIC-DA-016', 2, 3, NULL, true),
  ('LIC-DA-017', 2, 3, NULL, true),
  ('LIC-DA-018', 2, 3, NULL, true),
  ('LIC-DA-004', 2, 3, NULL, true),
  ('LIC-DA-005', 2, 3, NULL, true),
  ('LIC-DA-006', 2, 3, NULL, true),
  ('LIC-DA-019', 2, 3, NULL, true),
  ('LIC-DA-020', 2, 3, NULL, true),
  ('LIC-DA-021', 2, 3, NULL, true),
  ('LIC-DA-022', 2, 4, NULL, true),
  ('LIC-DA-023', 2, 4, NULL, true),
  ('LIC-DA-024', 2, 4, NULL, true),
  ('LIC-DA-004', 2, 4, NULL, true),
  ('LIC-DA-005', 2, 4, NULL, true),
  ('LIC-DA-006', 2, 4, NULL, true),
  ('LIC-DA-025', 2, 4, NULL, true),
  ('LIC-DA-026', 2, 4, NULL, true),
  ('LIC-DA-027', 2, 4, NULL, true),
  ('LIC-DA-020', 3, 5, NULL, true),
  ('LIC-DA-028', 3, 5, NULL, true),
  ('LIC-DA-029', 3, 5, NULL, true),
  ('LIC-DA-030', 3, 5, NULL, true),
  ('LIC-DA-031', 3, 5, NULL, true),
  ('LIC-DA-032', 3, 5, NULL, true),
  ('LIC-DA-004', 3, 5, NULL, true),
  ('LIC-DA-033', 3, 5, NULL, true),
  ('LIC-DA-034', 3, 6, NULL, true),
  ('LIC-DA-035', 3, 6, NULL, true),
  ('LIC-DA-036', 3, 6, NULL, true),
  ('LIC-DA-037', 3, 6, NULL, true),
  ('LIC-DA-038', 3, 6, NULL, true),
  ('LIC-DA-039', 3, 6, NULL, true),
  ('LIC-DA-040', 3, 6, NULL, true)
) v(code, y, sem, cr, mand) JOIN subject s ON s.code = v.code;

-- ISB LIC-DP --------------------------------------------------------------------------
INSERT INTO program (institution_id, code, name, description, cycle, duration_years, degree, capacity,
                     teaching_languages, career_outcomes, is_active)
SELECT id, 'LIC-DP', 'Licence Nationale en Droit Privé',
       'The National License in Private Law (Licence Nationale en Droit Privé) at ISB Sfax allows students to pursue legal studies after the baccalaureate. Taught in French, it covers civil, criminal, labor, commercial, corporate, and business law while building legal reasoning, analysis, and drafting skills. Understanding & Applying Legal Rules: Helps students interpret legal texts, identify applicable rules for each situation, and construct structured legal reasoning. Core Legal & Analytical Skills: Understand rules of civil, criminal, and labor law ; Analyze legal cases and understand legal procedures ; Draft legal documents using precise legal vocabulary and present clear arguments ; Examine links between society and law, including how social changes shape legal rules ; Comparative Law & International Context: Includes an introduction to comparative law so students discover other legal systems and situate Tunisian law within an international context.',
       'bachelor', 3, 'Licence Nationale en Droit Privé', NULL, ARRAY['fr']::text[],
       'Prepares graduates for legal careers across private and public sectors, as well as further studies (including Master''s programs or competitive entry exams / concours): Business Lawyer (Avocat d''affaires), Magistrate (Magistrat), Bailiff (Huissier), Notary (Notaire) — via competitive exam (sur concours) ; Legal Assistant (Assistant juridique), Judicial Administrator (Administrateur judiciaire) ; Corporate, Bank, or Insurance Legal Counsel (Juriste d''entreprise, de banque ou d''assurance) — subject to access conditions ; Labor Inspector (Inspecteur du travail), Public Service Advisor (Conseiller des services publics - ENA) ; Foreign Affairs Advisor (Conseiller des affaires étrangères)', true
FROM institution WHERE code = 'ISB'
ON CONFLICT (institution_id, code) DO UPDATE SET name = EXCLUDED.name, description = EXCLUDED.description,
  cycle = EXCLUDED.cycle, duration_years = EXCLUDED.duration_years, degree = EXCLUDED.degree,
  capacity = NULL, teaching_languages = EXCLUDED.teaching_languages,
  career_outcomes = EXCLUDED.career_outcomes, is_active = true;
UPDATE specialty SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-DP');
UPDATE admission_requirement SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-DP') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE tuition_fee SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-DP') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE payment_plan SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-DP') AND status <> 'archived' AND published_by_id IS NULL;
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-DP'), 'admission', 'bac_series', 'Baccalauréat (toutes sections).', ARRAY['Mathématiques', 'Sciences expérimentales', 'Technique', 'Informatique', 'Économie et gestion', 'Lettres', 'Sport']::text[],
  NULL, NULL, true, 1, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-DP'), 'admission', 'document', 'Pièces du dossier et étapes d''inscription : auprès du service des admissions de l''ISB ou en ligne sur www.isb.tn.', NULL,
  NULL, NULL, true, 2, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-DP'), 'admission', 'other', 'Date limite d''inscription : 15 septembre.', NULL,
  NULL, NULL, true, 3, 'published', DATE '2026-09-01', now());
UPDATE curriculum SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-DP') AND academic_year = '2026-2027';
INSERT INTO subject (code, name) VALUES ('LIC-DP-001', 'Constitutional Law: General Theory (Droit constitutionnel : Théorie générale)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DP-002', 'Introduction to the Study of Objective Law (Introduction à l''étude du droit objectif)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DP-003', 'General Theory of Subjective Rights (Théorie générale du droit subjectif)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DP-004', 'French Legal (Français juridique)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DP-005', 'Legal English (Anglais juridique)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DP-006', 'Computer Science (Informatique)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DP-007', 'Legal Methodology (Méthodologie juridique)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DP-008', 'Human Rights (Droits de l''homme)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DP-009', 'Introduction to Muslim Law (Introduction au droit musulman)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DP-010', 'Constitutional Law: Political Systems (Droit constitutionnel : systèmes politiques)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DP-011', 'Administrative Organization (Organisation administrative)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DP-012', 'Property Law (Droit des biens)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DP-013', 'Political Sociology (Sociologie politique)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DP-014', 'General Criminal Law (Droit pénal général)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DP-015', 'Jurisdictional Organization in Tunisia (Organisation juridictionnelle en Tunisie)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DP-016', 'Public Finances (Finances publiques)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DP-017', 'Administrative Activity (Activité administrative)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DP-018', 'General Theory of Obligations: The Contract (Théorie générale de l''obligation : le contrat)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DP-019', 'Sustainable Development Law (Droit du développement durable)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DP-020', 'Commercial Law (Droit commercial)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DP-021', 'Criminal Procedure (Procédure pénale)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DP-022', 'Administrative Litigation (Contentieux administratif)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DP-023', 'General Theory of Obligation: Liability (Théorie générale de l''obligation : la responsabilité)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DP-024', 'Family Law (Droit de la famille)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DP-025', 'Parliamentary Law (Droit parlementaire)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DP-026', 'Civil Procedure (Procédure civile)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DP-027', 'Introduction to General Accounting (Introduction à la comptabilité générale)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DP-028', 'Law of Special Contracts (Contrats commerciaux)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DP-029', 'Private International Law (Droit international des affaires)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DP-030', 'Labor Law (Droit du travail)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DP-031', 'Special Criminal Law (Droit pénal spécial)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DP-032', 'Enforcement Procedures / Introduction to Banking Law (Introduction au droit bancaire)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DP-033', 'Business Creation (Création d''entreprise)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DP-034', 'Law of Securities / Financial Markets Law (Droit des marchés financiers)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DP-035', 'Corporate Law (Droit des sociétés)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DP-036', 'Insolvency Law (Droit des procédures collectives)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DP-037', 'Communication Techniques and Personal Development (Techniques de communication et développement personnel)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DP-038', 'Commercial Paper and Means of Payment (Droit des effets de commerce et des instruments de paiement)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-DP-039', 'Transport Law and Insurance / Intellectual Property Law / Corporate Taxation (Droit de la propriété intellectuelle, Fiscalité de l''entreprise)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO curriculum (program_id, specialty_id, academic_year, version, description, is_active)
SELECT (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-DP'), NULL, '2026-2027',
  coalesce((SELECT max(version) FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-DP')
            AND specialty_id IS NOT DISTINCT FROM NULL AND academic_year = '2026-2027'), 0) + 1,
  'Tronc commun — plan d''études officiel ISB (base de connaissances)', true;
INSERT INTO curriculum_subject (curriculum_id, subject_id, study_year, semester, credits, is_mandatory)
SELECT (SELECT id FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-DP') AND specialty_id IS NOT DISTINCT FROM NULL AND academic_year = '2026-2027' AND is_active), s.id, v.y, v.sem, v.cr::smallint, v.mand FROM (VALUES
  ('LIC-DP-001', 1, 1, NULL, true),
  ('LIC-DP-002', 1, 1, NULL, true),
  ('LIC-DP-003', 1, 1, NULL, true),
  ('LIC-DP-004', 1, 1, NULL, true),
  ('LIC-DP-005', 1, 1, NULL, true),
  ('LIC-DP-006', 1, 1, NULL, true),
  ('LIC-DP-007', 1, 1, NULL, true),
  ('LIC-DP-008', 1, 1, NULL, true),
  ('LIC-DP-009', 1, 1, NULL, true),
  ('LIC-DP-010', 1, 2, NULL, true),
  ('LIC-DP-011', 1, 2, NULL, true),
  ('LIC-DP-012', 1, 2, NULL, true),
  ('LIC-DP-004', 1, 2, NULL, true),
  ('LIC-DP-005', 1, 2, NULL, true),
  ('LIC-DP-006', 1, 2, NULL, true),
  ('LIC-DP-013', 1, 2, NULL, true),
  ('LIC-DP-014', 1, 2, NULL, true),
  ('LIC-DP-015', 1, 2, NULL, true),
  ('LIC-DP-016', 2, 3, NULL, true),
  ('LIC-DP-017', 2, 3, NULL, true),
  ('LIC-DP-018', 2, 3, NULL, true),
  ('LIC-DP-004', 2, 3, NULL, true),
  ('LIC-DP-005', 2, 3, NULL, true),
  ('LIC-DP-006', 2, 3, NULL, true),
  ('LIC-DP-019', 2, 3, NULL, true),
  ('LIC-DP-020', 2, 3, NULL, true),
  ('LIC-DP-021', 2, 3, NULL, true),
  ('LIC-DP-022', 2, 4, NULL, true),
  ('LIC-DP-023', 2, 4, NULL, true),
  ('LIC-DP-024', 2, 4, NULL, true),
  ('LIC-DP-004', 2, 4, NULL, true),
  ('LIC-DP-005', 2, 4, NULL, true),
  ('LIC-DP-006', 2, 4, NULL, true),
  ('LIC-DP-025', 2, 4, NULL, true),
  ('LIC-DP-026', 2, 4, NULL, true),
  ('LIC-DP-027', 2, 4, NULL, true),
  ('LIC-DP-020', 3, 5, NULL, true),
  ('LIC-DP-028', 3, 5, NULL, true),
  ('LIC-DP-029', 3, 5, NULL, true),
  ('LIC-DP-030', 3, 5, NULL, true),
  ('LIC-DP-031', 3, 5, NULL, true),
  ('LIC-DP-032', 3, 5, NULL, true),
  ('LIC-DP-004', 3, 5, NULL, true),
  ('LIC-DP-033', 3, 5, NULL, true),
  ('LIC-DP-034', 3, 6, NULL, true),
  ('LIC-DP-035', 3, 6, NULL, true),
  ('LIC-DP-036', 3, 6, NULL, true),
  ('LIC-DP-004', 3, 6, NULL, true),
  ('LIC-DP-037', 3, 6, NULL, true),
  ('LIC-DP-038', 3, 6, NULL, true),
  ('LIC-DP-039', 3, 6, NULL, true)
) v(code, y, sem, cr, mand) JOIN subject s ON s.code = v.code;

-- ISB LIC-GEST ------------------------------------------------------------------------
INSERT INTO program (institution_id, code, name, description, cycle, duration_years, degree, capacity,
                     teaching_languages, career_outcomes, is_active)
SELECT id, 'LIC-GEST', 'Licence Nationale en Gestion',
       'The National License in Management (Licence Nationale en Gestion) at ISB Sfax is a versatile three-year program taught in French that combines theoretical instruction, practical applications, case studies, workshops, and teamwork. It aims to develop: Critical analytical skills and problem-solving capabilities ; Open-mindedness and adaptability to organizational challenges ; Self-directed learning skills to stand out on the job market ; Progressive mastery of digital and emerging tools, including Data Analysis, Power BI, Advanced Excel, Artificial Intelligence, and professional management software (such as GPAO)',
       'bachelor', 3, 'Licence Nationale en Gestion', NULL, ARRAY['fr']::text[],
       'Graduates can enter the private or public sector, launch a startup/project, or pursue specialized professional or research Master''s degrees in Marketing, Finance, Management, Accounting, or Human Resources Management.', true
FROM institution WHERE code = 'ISB'
ON CONFLICT (institution_id, code) DO UPDATE SET name = EXCLUDED.name, description = EXCLUDED.description,
  cycle = EXCLUDED.cycle, duration_years = EXCLUDED.duration_years, degree = EXCLUDED.degree,
  capacity = NULL, teaching_languages = EXCLUDED.teaching_languages,
  career_outcomes = EXCLUDED.career_outcomes, is_active = true;
INSERT INTO specialty (program_id, name, description, is_active) VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST'), 'Comptabilité', NULL, true)
ON CONFLICT (program_id, name) DO UPDATE SET description = coalesce(EXCLUDED.description, specialty.description), is_active = true;
INSERT INTO specialty (program_id, name, description, is_active) VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST'), 'Finance', NULL, true)
ON CONFLICT (program_id, name) DO UPDATE SET description = coalesce(EXCLUDED.description, specialty.description), is_active = true;
INSERT INTO specialty (program_id, name, description, is_active) VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST'), 'Management', NULL, true)
ON CONFLICT (program_id, name) DO UPDATE SET description = coalesce(EXCLUDED.description, specialty.description), is_active = true;
INSERT INTO specialty (program_id, name, description, is_active) VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST'), 'Gestion des Ressources Humaines', NULL, true)
ON CONFLICT (program_id, name) DO UPDATE SET description = coalesce(EXCLUDED.description, specialty.description), is_active = true;
INSERT INTO specialty (program_id, name, description, is_active) VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST'), 'Marketing', NULL, true)
ON CONFLICT (program_id, name) DO UPDATE SET description = coalesce(EXCLUDED.description, specialty.description), is_active = true;
INSERT INTO specialty (program_id, name, description, is_active) VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST'), 'Supply Chain Management', NULL, true)
ON CONFLICT (program_id, name) DO UPDATE SET description = coalesce(EXCLUDED.description, specialty.description), is_active = true;
UPDATE specialty SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST') AND name <> ALL(ARRAY['Comptabilité', 'Finance', 'Management', 'Gestion des Ressources Humaines', 'Marketing', 'Supply Chain Management']::text[]);
UPDATE admission_requirement SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE tuition_fee SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE payment_plan SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST') AND status <> 'archived' AND published_by_id IS NULL;
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST'), 'admission', 'bac_series', 'Baccalauréat (toutes sections).', ARRAY['Mathématiques', 'Sciences expérimentales', 'Technique', 'Informatique', 'Économie et gestion', 'Lettres', 'Sport']::text[],
  NULL, NULL, true, 1, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST'), 'admission', 'document', 'Pièces du dossier et étapes d''inscription : auprès du service des admissions de l''ISB ou en ligne sur www.isb.tn.', NULL,
  NULL, NULL, true, 2, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST'), 'admission', 'other', 'Date limite d''inscription : 15 septembre.', NULL,
  NULL, NULL, true, 3, 'published', DATE '2026-09-01', now());
UPDATE curriculum SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST') AND academic_year = '2026-2027';
INSERT INTO subject (code, name) VALUES ('LIC-GEST-001', 'Principles of Management 1') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-002', 'Financial Accounting I') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-003', 'Microeconomics') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-004', 'Mathematics 1') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-005', 'Introduction to Law') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-006', 'Financial Mathematics') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-007', 'University Study') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-008', 'Professional French 1') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-009', 'Digital Skills 1') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-010', 'Principles of Management 2') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-011', 'Financial Accounting II') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-012', 'Mathematics 2') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-013', 'Descriptive Statistics and Probability') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-014', 'Macroeconomics') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-015', 'Commercial Company Law') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-016', 'English 1') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-017', 'Professional French 2') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-018', 'Learning to Learn') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-019', 'Fundamentals of Management') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-020', 'Management Accounting') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-021', 'Fundamentals of Marketing') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-022', 'Practical Activities') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-023', 'English 2') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-024', 'Personal Development') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-025', 'Taxation') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-026', 'Inferential Statistics') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-027', 'Fundamentals of HRM') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-028', 'Financial Diagnosis') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-029', 'Production Management') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-030', 'Internship Report Methodology') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-031', 'English 3') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-032', 'Professional Integration') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-033', 'Operations Research') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-034', 'Business Economics') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-035', 'Intermediate Accounting 1') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-036', 'Personal Income Tax and Corporate Tax') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-037', 'Commercial Company Law 2') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-038', 'Intermediate Accounting 2') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-039', 'Internal Control') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-040', 'VAT and Consumer Tax') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-041', 'Payment Instruments and Credit Law') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-042', 'Advanced Accounting') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-043', 'Management Control') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-044', 'Conceptual Framework of Accounting') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-045', 'Accounting Case Studies') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-046', 'English 4') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-047', 'Entrepreneurship') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-048', 'Portfolio Management') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-049', 'Company Valuation and Mergers') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-050', 'Auditing') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-051', 'International Accounting') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-052', 'Financial Decisions') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-053', 'Final-Year Project') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-054', 'English 5') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-055', 'Accounting Software') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-056', 'Tax Benefits') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-057', 'Consolidated Accounting') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-058', 'International Financial Management') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-059', 'Management of Financial Institutions') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-060', 'Applied Econometrics in Finance') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-061', 'Finance Case Studies') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-062', 'Derivative Products and Financial Risks') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-063', 'Quantitative and Qualitative Analysis') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-064', 'Financial Engineering and Corporate Financing') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-065', 'Corporate Financial Policies') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-066', 'Tutored Project') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-067', 'Management Software') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-068', 'Financial Theories') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-069', 'Business Game') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-070', 'Theory of Organizations') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-071', 'Project Management') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-072', 'Quality Management and Certification') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-073', 'Internship Report Elaboration and Validation') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-074', 'Leadership and Management Skills') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-075', 'Knowledge Management') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-076', 'Labor Law') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-077', 'Innovation Management and Entrepreneurship') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-078', 'Digital Transformation and Information Systems Management') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-079', 'Strategic Management') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-080', 'Internationalization Strategy') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-081', 'Business Strategy Games') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-082', 'Organizational Psychology') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-083', 'Human Resources Management Practices') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-084', 'Social Security Law') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-085', 'Information Systems') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-086', 'Social Audit') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-087', 'Marketing Case Studies') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-088', 'Distribution Strategies') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-089', 'Marketing Communication') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-090', 'Marketing Data Analysis') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-091', 'Integrated Management Software') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-092', 'International Marketing') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-093', 'Special Topics in Marketing') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-094', 'Supply Chain Management') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-095', 'Quality, Health, Safety and Environment') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-096', 'Process Modeling, Analysis and Optimization') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-097', 'Statistical Process Control') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-098', 'Logistics Process Performance Management') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-099', 'Transportation and Sustainable Logistics') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-100', 'Operations Management') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-101', 'Logistics Network Optimization') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-102', 'Management Software (PAM/PAO)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-GEST-103', 'Lean Manufacturing') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO curriculum (program_id, specialty_id, academic_year, version, description, is_active)
SELECT (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST'), NULL, '2026-2027',
  coalesce((SELECT max(version) FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST')
            AND specialty_id IS NOT DISTINCT FROM NULL AND academic_year = '2026-2027'), 0) + 1,
  'Tronc commun — plan d''études officiel ISB (base de connaissances)', true;
INSERT INTO curriculum_subject (curriculum_id, subject_id, study_year, semester, credits, is_mandatory)
SELECT (SELECT id FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST') AND specialty_id IS NOT DISTINCT FROM NULL AND academic_year = '2026-2027' AND is_active), s.id, v.y, v.sem, v.cr::smallint, v.mand FROM (VALUES
  ('LIC-GEST-001', 1, 1, NULL, true),
  ('LIC-GEST-002', 1, 1, NULL, true),
  ('LIC-GEST-003', 1, 1, NULL, true),
  ('LIC-GEST-004', 1, 1, NULL, true),
  ('LIC-GEST-005', 1, 1, NULL, true),
  ('LIC-GEST-006', 1, 1, NULL, true),
  ('LIC-GEST-007', 1, 1, NULL, true),
  ('LIC-GEST-008', 1, 1, NULL, true),
  ('LIC-GEST-009', 1, 1, NULL, true),
  ('LIC-GEST-010', 1, 2, NULL, true),
  ('LIC-GEST-011', 1, 2, NULL, true),
  ('LIC-GEST-012', 1, 2, NULL, true),
  ('LIC-GEST-013', 1, 2, NULL, true),
  ('LIC-GEST-014', 1, 2, NULL, true),
  ('LIC-GEST-015', 1, 2, NULL, true),
  ('LIC-GEST-016', 1, 2, NULL, true),
  ('LIC-GEST-017', 1, 2, NULL, true),
  ('LIC-GEST-018', 1, 2, NULL, true),
  ('LIC-GEST-019', 2, 3, NULL, true),
  ('LIC-GEST-020', 2, 3, NULL, true),
  ('LIC-GEST-021', 2, 3, NULL, true),
  ('LIC-GEST-022', 2, 3, NULL, true),
  ('LIC-GEST-023', 2, 3, NULL, true),
  ('LIC-GEST-024', 2, 3, NULL, true),
  ('LIC-GEST-025', 2, 3, NULL, true),
  ('LIC-GEST-026', 2, 3, NULL, true),
  ('LIC-GEST-027', 2, 4, NULL, true),
  ('LIC-GEST-028', 2, 4, NULL, true),
  ('LIC-GEST-029', 2, 4, NULL, true),
  ('LIC-GEST-030', 2, 4, NULL, true),
  ('LIC-GEST-031', 2, 4, NULL, true),
  ('LIC-GEST-032', 2, 4, NULL, true),
  ('LIC-GEST-033', 2, 4, NULL, true),
  ('LIC-GEST-034', 2, 4, NULL, true)
) v(code, y, sem, cr, mand) JOIN subject s ON s.code = v.code;
INSERT INTO curriculum (program_id, specialty_id, academic_year, version, description, is_active)
SELECT (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST'), (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST') AND name = 'Comptabilité'), '2026-2027',
  coalesce((SELECT max(version) FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST')
            AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST') AND name = 'Comptabilité') AND academic_year = '2026-2027'), 0) + 1,
  'Parcours Comptabilité — plan d''études officiel ISB (base de connaissances) ; s''ajoute au tronc commun de la formation', true;
INSERT INTO curriculum_subject (curriculum_id, subject_id, study_year, semester, credits, is_mandatory)
SELECT (SELECT id FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST') AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST') AND name = 'Comptabilité') AND academic_year = '2026-2027' AND is_active), s.id, v.y, v.sem, v.cr::smallint, v.mand FROM (VALUES
  ('LIC-GEST-035', 2, 3, NULL, true),
  ('LIC-GEST-020', 2, 3, NULL, true),
  ('LIC-GEST-022', 2, 3, NULL, true),
  ('LIC-GEST-036', 2, 3, NULL, true),
  ('LIC-GEST-023', 2, 3, NULL, true),
  ('LIC-GEST-024', 2, 3, NULL, true),
  ('LIC-GEST-037', 2, 3, NULL, true),
  ('LIC-GEST-026', 2, 3, NULL, true),
  ('LIC-GEST-038', 2, 4, NULL, true),
  ('LIC-GEST-039', 2, 4, NULL, true),
  ('LIC-GEST-040', 2, 4, NULL, true),
  ('LIC-GEST-030', 2, 4, NULL, true),
  ('LIC-GEST-031', 2, 4, NULL, true),
  ('LIC-GEST-032', 2, 4, NULL, true),
  ('LIC-GEST-028', 2, 4, NULL, true),
  ('LIC-GEST-041', 2, 4, NULL, true),
  ('LIC-GEST-042', 3, 5, NULL, true),
  ('LIC-GEST-043', 3, 5, NULL, true),
  ('LIC-GEST-044', 3, 5, NULL, true),
  ('LIC-GEST-045', 3, 5, NULL, true),
  ('LIC-GEST-046', 3, 5, NULL, true),
  ('LIC-GEST-047', 3, 5, NULL, true),
  ('LIC-GEST-048', 3, 5, NULL, true),
  ('LIC-GEST-049', 3, 5, NULL, true),
  ('LIC-GEST-050', 3, 6, NULL, true),
  ('LIC-GEST-051', 3, 6, NULL, true),
  ('LIC-GEST-052', 3, 6, NULL, true),
  ('LIC-GEST-053', 3, 6, NULL, true),
  ('LIC-GEST-054', 3, 6, NULL, true),
  ('LIC-GEST-055', 3, 6, NULL, true),
  ('LIC-GEST-056', 3, 6, NULL, true),
  ('LIC-GEST-057', 3, 6, NULL, true)
) v(code, y, sem, cr, mand) JOIN subject s ON s.code = v.code;
INSERT INTO curriculum (program_id, specialty_id, academic_year, version, description, is_active)
SELECT (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST'), (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST') AND name = 'Finance'), '2026-2027',
  coalesce((SELECT max(version) FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST')
            AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST') AND name = 'Finance') AND academic_year = '2026-2027'), 0) + 1,
  'Parcours Finance — plan d''études officiel ISB (base de connaissances) ; s''ajoute au tronc commun de la formation', true;
INSERT INTO curriculum_subject (curriculum_id, subject_id, study_year, semester, credits, is_mandatory)
SELECT (SELECT id FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST') AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST') AND name = 'Finance') AND academic_year = '2026-2027' AND is_active), s.id, v.y, v.sem, v.cr::smallint, v.mand FROM (VALUES
  ('LIC-GEST-058', 3, 5, NULL, true),
  ('LIC-GEST-059', 3, 5, NULL, true),
  ('LIC-GEST-060', 3, 5, NULL, true),
  ('LIC-GEST-048', 3, 5, NULL, true),
  ('LIC-GEST-061', 3, 5, NULL, true),
  ('LIC-GEST-031', 3, 5, NULL, true),
  ('LIC-GEST-047', 3, 5, NULL, true),
  ('LIC-GEST-062', 3, 5, NULL, true),
  ('LIC-GEST-063', 3, 5, NULL, true),
  ('LIC-GEST-064', 3, 6, NULL, true),
  ('LIC-GEST-065', 3, 6, NULL, true),
  ('LIC-GEST-043', 3, 6, NULL, true),
  ('LIC-GEST-066', 3, 6, NULL, true),
  ('LIC-GEST-046', 3, 6, NULL, true),
  ('LIC-GEST-067', 3, 6, NULL, true),
  ('LIC-GEST-068', 3, 6, NULL, true),
  ('LIC-GEST-069', 3, 6, NULL, true)
) v(code, y, sem, cr, mand) JOIN subject s ON s.code = v.code;
INSERT INTO curriculum (program_id, specialty_id, academic_year, version, description, is_active)
SELECT (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST'), (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST') AND name = 'Management'), '2026-2027',
  coalesce((SELECT max(version) FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST')
            AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST') AND name = 'Management') AND academic_year = '2026-2027'), 0) + 1,
  'Parcours Management — plan d''études officiel ISB (base de connaissances) ; s''ajoute au tronc commun de la formation', true;
INSERT INTO curriculum_subject (curriculum_id, subject_id, study_year, semester, credits, is_mandatory)
SELECT (SELECT id FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST') AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST') AND name = 'Management') AND academic_year = '2026-2027' AND is_active), s.id, v.y, v.sem, v.cr::smallint, v.mand FROM (VALUES
  ('LIC-GEST-070', 3, 5, NULL, true),
  ('LIC-GEST-063', 3, 5, NULL, true),
  ('LIC-GEST-071', 3, 5, NULL, true),
  ('LIC-GEST-072', 3, 5, NULL, true),
  ('LIC-GEST-073', 3, 5, NULL, true),
  ('LIC-GEST-031', 3, 5, NULL, true),
  ('LIC-GEST-074', 3, 5, NULL, true),
  ('LIC-GEST-075', 3, 5, NULL, true),
  ('LIC-GEST-076', 3, 5, NULL, true),
  ('LIC-GEST-077', 3, 6, NULL, true),
  ('LIC-GEST-078', 3, 6, NULL, true),
  ('LIC-GEST-079', 3, 6, NULL, true),
  ('LIC-GEST-043', 3, 6, NULL, true),
  ('LIC-GEST-066', 3, 6, NULL, true),
  ('LIC-GEST-046', 3, 6, NULL, true),
  ('LIC-GEST-067', 3, 6, NULL, true),
  ('LIC-GEST-080', 3, 6, NULL, true),
  ('LIC-GEST-081', 3, 6, NULL, true)
) v(code, y, sem, cr, mand) JOIN subject s ON s.code = v.code;
INSERT INTO curriculum (program_id, specialty_id, academic_year, version, description, is_active)
SELECT (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST'), (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST') AND name = 'Gestion des Ressources Humaines'), '2026-2027',
  coalesce((SELECT max(version) FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST')
            AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST') AND name = 'Gestion des Ressources Humaines') AND academic_year = '2026-2027'), 0) + 1,
  'Parcours Gestion des Ressources Humaines — plan d''études officiel ISB (base de connaissances) ; s''ajoute au tronc commun de la formation', true;
INSERT INTO curriculum_subject (curriculum_id, subject_id, study_year, semester, credits, is_mandatory)
SELECT (SELECT id FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST') AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST') AND name = 'Gestion des Ressources Humaines') AND academic_year = '2026-2027' AND is_active), s.id, v.y, v.sem, v.cr::smallint, v.mand FROM (VALUES
  ('LIC-GEST-070', 3, 5, NULL, true),
  ('LIC-GEST-082', 3, 5, NULL, true),
  ('LIC-GEST-076', 3, 5, NULL, true),
  ('LIC-GEST-072', 3, 5, NULL, true),
  ('LIC-GEST-073', 3, 5, NULL, true),
  ('LIC-GEST-031', 3, 5, NULL, true),
  ('LIC-GEST-047', 3, 5, NULL, true),
  ('LIC-GEST-074', 3, 5, NULL, true),
  ('LIC-GEST-083', 3, 6, NULL, true),
  ('LIC-GEST-079', 3, 6, NULL, true),
  ('LIC-GEST-084', 3, 6, NULL, true),
  ('LIC-GEST-085', 3, 6, NULL, true),
  ('LIC-GEST-066', 3, 6, NULL, true),
  ('LIC-GEST-046', 3, 6, NULL, true),
  ('LIC-GEST-067', 3, 6, NULL, true),
  ('LIC-GEST-086', 3, 6, NULL, true),
  ('LIC-GEST-081', 3, 6, NULL, true)
) v(code, y, sem, cr, mand) JOIN subject s ON s.code = v.code;
INSERT INTO curriculum (program_id, specialty_id, academic_year, version, description, is_active)
SELECT (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST'), (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST') AND name = 'Marketing'), '2026-2027',
  coalesce((SELECT max(version) FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST')
            AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST') AND name = 'Marketing') AND academic_year = '2026-2027'), 0) + 1,
  'Parcours Marketing — plan d''études officiel ISB (base de connaissances) ; s''ajoute au tronc commun de la formation', true;
INSERT INTO curriculum_subject (curriculum_id, subject_id, study_year, semester, credits, is_mandatory)
SELECT (SELECT id FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST') AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST') AND name = 'Marketing') AND academic_year = '2026-2027' AND is_active), s.id, v.y, v.sem, v.cr::smallint, v.mand FROM (VALUES
  ('LIC-GEST-027', 3, 5, NULL, true),
  ('LIC-GEST-028', 3, 5, NULL, true),
  ('LIC-GEST-029', 3, 5, NULL, true),
  ('LIC-GEST-087', 3, 5, NULL, true),
  ('LIC-GEST-023', 3, 5, NULL, true),
  ('LIC-GEST-032', 3, 5, NULL, true),
  ('LIC-GEST-033', 3, 5, NULL, true),
  ('LIC-GEST-034', 3, 5, NULL, true),
  ('LIC-GEST-088', 3, 6, NULL, true),
  ('LIC-GEST-089', 3, 6, NULL, true),
  ('LIC-GEST-090', 3, 6, NULL, true),
  ('LIC-GEST-066', 3, 6, NULL, true),
  ('LIC-GEST-046', 3, 6, NULL, true),
  ('LIC-GEST-091', 3, 6, NULL, true),
  ('LIC-GEST-092', 3, 6, NULL, true),
  ('LIC-GEST-093', 3, 6, NULL, true)
) v(code, y, sem, cr, mand) JOIN subject s ON s.code = v.code;
INSERT INTO curriculum (program_id, specialty_id, academic_year, version, description, is_active)
SELECT (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST'), (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST') AND name = 'Supply Chain Management'), '2026-2027',
  coalesce((SELECT max(version) FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST')
            AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST') AND name = 'Supply Chain Management') AND academic_year = '2026-2027'), 0) + 1,
  'Parcours Supply Chain Management — plan d''études officiel ISB (base de connaissances) ; s''ajoute au tronc commun de la formation', true;
INSERT INTO curriculum_subject (curriculum_id, subject_id, study_year, semester, credits, is_mandatory)
SELECT (SELECT id FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST') AND specialty_id IS NOT DISTINCT FROM (SELECT id FROM specialty WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'LIC-GEST') AND name = 'Supply Chain Management') AND academic_year = '2026-2027' AND is_active), s.id, v.y, v.sem, v.cr::smallint, v.mand FROM (VALUES
  ('LIC-GEST-094', 3, 5, NULL, true),
  ('LIC-GEST-095', 3, 5, NULL, true),
  ('LIC-GEST-096', 3, 5, NULL, true),
  ('LIC-GEST-097', 3, 5, NULL, true),
  ('LIC-GEST-073', 3, 5, NULL, true),
  ('LIC-GEST-031', 3, 5, NULL, true),
  ('LIC-GEST-047', 3, 5, NULL, true),
  ('LIC-GEST-098', 3, 5, NULL, true),
  ('LIC-GEST-099', 3, 5, NULL, true),
  ('LIC-GEST-100', 3, 6, NULL, true),
  ('LIC-GEST-101', 3, 6, NULL, true),
  ('LIC-GEST-071', 3, 6, NULL, true),
  ('LIC-GEST-043', 3, 6, NULL, true),
  ('LIC-GEST-066', 3, 6, NULL, true),
  ('LIC-GEST-046', 3, 6, NULL, true),
  ('LIC-GEST-102', 3, 6, NULL, true),
  ('LIC-GEST-103', 3, 6, NULL, true),
  ('LIC-GEST-069', 3, 6, NULL, true)
) v(code, y, sem, cr, mand) JOIN subject s ON s.code = v.code;

-- ISB MP-COMPTA -----------------------------------------------------------------------
INSERT INTO program (institution_id, code, name, description, cycle, duration_years, degree, capacity,
                     teaching_languages, career_outcomes, is_active)
SELECT id, 'MP-COMPTA', 'Mastère Professionnel en Comptabilité',
       'The two-year Professional Master''s Degree in Accounting at ISB Sfax deepens expertise in accounting, auditing, taxation, finance, and management control. Delivered by university academics and experienced accounting/tax professionals, the program prepares students for leadership roles in corporate finance departments or audit and consulting firms. Core Disciplines: Advanced and international accounting (IFRS), taxation and corporate law, corporate and market finance, management and management control, financial and organizational audit, plus economics, information systems, strategy, and Business English. Preparation for the National Accounting Review / Expertise Exam: Covers the full accounting review syllabus (CES / Examen National de Révision Comptable), supported by complementary leveling modules for Bachelor''s graduates, intensive exam preparation sessions, potential scholarships for top Accounting Bachelor''s laureates, and personalized tutoring from a permanent accounting faculty member.',
       'master', 2, 'Mastère Professionnel en Comptabilité', NULL, ARRAY['fr']::text[],
       'Prepares graduates for roles in companies, audit/tax firms, and independent consulting, as well as further examination pathways (subject to statutory/regulatory conditions): Chartered Accountant / Statutory Auditor (Expert-Comptable / Commissaire aux comptes) — after passing the national accounting expertise exam ; Internal Auditor (Auditeur interne) ; Management Controller (Contrôleur de gestion) ; Tax Advisor (Conseiller fiscal) ; Independent Consultant in accounting, auditing, taxation, finance, or information systems', true
FROM institution WHERE code = 'ISB'
ON CONFLICT (institution_id, code) DO UPDATE SET name = EXCLUDED.name, description = EXCLUDED.description,
  cycle = EXCLUDED.cycle, duration_years = EXCLUDED.duration_years, degree = EXCLUDED.degree,
  capacity = NULL, teaching_languages = EXCLUDED.teaching_languages,
  career_outcomes = EXCLUDED.career_outcomes, is_active = true;
UPDATE specialty SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-COMPTA');
UPDATE admission_requirement SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-COMPTA') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE tuition_fee SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-COMPTA') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE payment_plan SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-COMPTA') AND status <> 'archived' AND published_by_id IS NULL;
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-COMPTA'), 'prerequisite', 'prior_diploma', 'Être titulaire d''une licence en comptabilité.', NULL,
  NULL, NULL, true, 1, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-COMPTA'), 'admission', 'entrance_exam', 'Étude du dossier par la commission du master puis entretien de sélection ; décision finale sur la base du dossier et de l''entretien.', NULL,
  NULL, NULL, true, 2, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-COMPTA'), 'admission', 'other', 'Date limite d''inscription : 16 septembre ; rentrée en octobre.', NULL,
  NULL, NULL, true, 3, 'published', DATE '2026-09-01', now());
UPDATE curriculum SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-COMPTA') AND academic_year = '2026-2027';
INSERT INTO subject (code, name) VALUES ('MP-COMPTA-001', 'International Financial Reporting Standards -1- (Normes internationales d''information financière -1-)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-COMPTA-002', 'Business Valuation and Consolidation (Évaluation et regroupements d''entreprises)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-COMPTA-003', 'Advanced Commercial Corporate Law (Droit des sociétés commerciales approfondi)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-COMPTA-004', 'In-Depth Taxation (Fiscalité approfondie)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-COMPTA-005', 'Financial Markets and Asset Valuation (Marchés financiers et évaluation des actifs)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-COMPTA-006', 'Management Control — In-Depth and Strategic (Contrôle de gestion — approfondi et stratégique)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-COMPTA-007', 'International Economy (Économie internationale)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-COMPTA-008', 'Business English (Anglais des affaires)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-COMPTA-009', 'International Financial Reporting Standards -2- (Normes internationales d''information financière -2-)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-COMPTA-010', 'Financial Audit and Professional Ethics -1- (Audit financier et éthique professionnelle -1-)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-COMPTA-011', 'Insolvency Law (Droit des procédures collectives)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-COMPTA-012', 'Judicial Expertise and Arbitration (Expertise judiciaire et arbitrage)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-COMPTA-013', 'Tax Advantages (Les avantages fiscaux)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-COMPTA-014', 'Financial Engineering (Ingénierie financière)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-COMPTA-015', 'Corporate Finance (Finance d''entreprise)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-COMPTA-016', 'Consolidation of Financial Statements (Consolidation des états financiers)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-COMPTA-017', 'Financial Audit and Professional Ethics -2- (Audit financier et éthique professionnelle -2-)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-COMPTA-018', 'Auditing — Accounts and Contributions (Commissariat aux comptes et aux apports)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-COMPTA-019', 'Business Criminal Law (Droit pénal des affaires)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-COMPTA-020', 'International Taxation (Fiscalité internationale)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-COMPTA-021', 'Tax Audits and Litigation (Contrôle et contentieux en matière fiscale)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-COMPTA-022', 'International Finance (Finance internationale)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-COMPTA-023', 'Company Strategy (Stratégie de l''entreprise)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-COMPTA-024', 'Internship Dissertation Defense, Final Year Project, Internship Report (Soutenance de mémoire de stage, PFE, Rapport de stage)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO curriculum (program_id, specialty_id, academic_year, version, description, is_active)
SELECT (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-COMPTA'), NULL, '2026-2027',
  coalesce((SELECT max(version) FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-COMPTA')
            AND specialty_id IS NOT DISTINCT FROM NULL AND academic_year = '2026-2027'), 0) + 1,
  'Tronc commun — plan d''études officiel ISB (base de connaissances)', true;
INSERT INTO curriculum_subject (curriculum_id, subject_id, study_year, semester, credits, is_mandatory)
SELECT (SELECT id FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-COMPTA') AND specialty_id IS NOT DISTINCT FROM NULL AND academic_year = '2026-2027' AND is_active), s.id, v.y, v.sem, v.cr::smallint, v.mand FROM (VALUES
  ('MP-COMPTA-001', 1, 1, NULL, true),
  ('MP-COMPTA-002', 1, 1, NULL, true),
  ('MP-COMPTA-003', 1, 1, NULL, true),
  ('MP-COMPTA-004', 1, 1, NULL, true),
  ('MP-COMPTA-005', 1, 1, NULL, true),
  ('MP-COMPTA-006', 1, 1, NULL, true),
  ('MP-COMPTA-007', 1, 1, NULL, true),
  ('MP-COMPTA-008', 1, 1, NULL, true),
  ('MP-COMPTA-009', 1, 2, NULL, true),
  ('MP-COMPTA-010', 1, 2, NULL, true),
  ('MP-COMPTA-011', 1, 2, NULL, true),
  ('MP-COMPTA-012', 1, 2, NULL, true),
  ('MP-COMPTA-013', 1, 2, NULL, true),
  ('MP-COMPTA-014', 1, 2, NULL, true),
  ('MP-COMPTA-015', 1, 2, NULL, true),
  ('MP-COMPTA-016', 2, 3, NULL, true),
  ('MP-COMPTA-017', 2, 3, NULL, true),
  ('MP-COMPTA-018', 2, 3, NULL, true),
  ('MP-COMPTA-019', 2, 3, NULL, true),
  ('MP-COMPTA-020', 2, 3, NULL, true),
  ('MP-COMPTA-021', 2, 3, NULL, true),
  ('MP-COMPTA-022', 2, 3, NULL, true),
  ('MP-COMPTA-023', 2, 3, NULL, true),
  ('MP-COMPTA-024', 2, 4, NULL, true)
) v(code, y, sem, cr, mand) JOIN subject s ON s.code = v.code;

-- ISB MP-FIN --------------------------------------------------------------------------
INSERT INTO program (institution_id, code, name, description, cycle, duration_years, degree, capacity,
                     teaching_languages, career_outcomes, is_active)
SELECT id, 'MP-FIN', 'Mastère Professionnel en Finance d''Entreprise et Ingénierie Financière — option Finance Digitale',
       'The Master''s program in Corporate Finance and Financial Engineering at ISB Sfax prepares students for finance careers and leadership positions. It combines academic rigor with practical application and integrates a Digital Finance specialization addressing digital transformations in the financial sector. Practical & Applied Focus: Builds skills to analyze financial situations, inform strategic decisions, and connect theory to field realities through senior industry practitioners, seminars, and certified training modules. Corporate Finance & Financial Engineering: Deepens mastery of business valuation, financial analysis, financial structuring, international risk management, and Islamic finance. Digital Finance & FinTech: Incorporates modern financial tools and digital finance topics, including Python modeling, big data, artificial intelligence, and blockchain.',
       'master', 2, 'Mastère Professionnel en Finance d''Entreprise et Ingénierie Financière', NULL, ARRAY['fr']::text[],
       'Prepares graduates for roles across corporate finance, banking, market/investment finance, risk management, and FinTech: Financial Analyst / Credit Analyst (Analyste financier) ; Financial Engineer / Financial Engineering Advisor (Conseiller en ingénierie financière) ; Financial Risk Manager (Gestionnaire de risque financier) ; Portfolio Manager (Gestionnaire de portefeuille) ; Banker / Bank Inspector (Banquier) ; Chief Financial Officer / Financial Director (Directeur financier) ; Mergers & Acquisitions (M&A) Project Manager / Financial Engineering Project Manager ; Financial Auditor (Auditeur financier) ; Stockbroker / Market Intermediary (Intermédiaire en bourse) ; Head of Quantitative Analysis in Finance (Responsable analyse quantitative en finance) ; Head of Dealing / FX Room (Responsable de salle de marché) ; FinTech Startup Founder / Specialist (Start up FinTech)', true
FROM institution WHERE code = 'ISB'
ON CONFLICT (institution_id, code) DO UPDATE SET name = EXCLUDED.name, description = EXCLUDED.description,
  cycle = EXCLUDED.cycle, duration_years = EXCLUDED.duration_years, degree = EXCLUDED.degree,
  capacity = NULL, teaching_languages = EXCLUDED.teaching_languages,
  career_outcomes = EXCLUDED.career_outcomes, is_active = true;
INSERT INTO specialty (program_id, name, description, is_active) VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-FIN'), 'Finance Digitale', NULL, true)
ON CONFLICT (program_id, name) DO UPDATE SET description = coalesce(EXCLUDED.description, specialty.description), is_active = true;
UPDATE specialty SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-FIN') AND name <> ALL(ARRAY['Finance Digitale']::text[]);
UPDATE admission_requirement SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-FIN') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE tuition_fee SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-FIN') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE payment_plan SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-FIN') AND status <> 'archived' AND published_by_id IS NULL;
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-FIN'), 'prerequisite', 'prior_diploma', 'Licence ou master en gestion, finance, comptabilité ou économie (ou diplôme équivalent).', NULL,
  NULL, NULL, true, 1, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-FIN'), 'admission', 'entrance_exam', 'Étude du dossier par la commission du master puis entretien de sélection ; décision finale sur la base du dossier et de l''entretien.', NULL,
  NULL, NULL, true, 2, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-FIN'), 'admission', 'other', 'Date limite d''inscription : 16 septembre.', NULL,
  NULL, NULL, true, 3, 'published', DATE '2026-09-01', now());
UPDATE curriculum SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-FIN') AND academic_year = '2026-2027';
INSERT INTO subject (code, name) VALUES ('MP-FIN-001', 'Contemporary Economy (Économie contemporaine)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-FIN-002', 'Business Law (Droit des affaires)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-FIN-003', 'Taxation of Financial Instruments (Fiscalité des instruments financiers)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-FIN-004', 'Business English 1 (Anglais des affaires 1)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-FIN-005', 'Business Communication 1 (Communication des affaires 1)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-FIN-006', 'Investment and Financing Decision (Décision d''investissement et de financement)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-FIN-007', 'Financial Diagnosis and Cash Management (Diagnostic financier et Gestion de trésorerie)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-FIN-008', 'Management and CG (Management et CG)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-FIN-009', 'Microstructure and Organization of Financial Markets (Microstructure et organisation des marchés financiers)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-FIN-010', 'Financing of International Trade Operations (Financement des opérations du commerce international)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-FIN-011', 'International Finance (Finance Internationale)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-FIN-012', 'Portfolio Management (Gestion de Portefeuille)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-FIN-013', 'Stock Market Analysis (Analyse Boursière)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-FIN-014', 'Business English 2 (Anglais des Affaires 2)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-FIN-015', 'Business Communication 2 (Communication des Affaires 2)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-FIN-016', 'Foreign Exchange Trading Room Simulation (Simulation en salle de marché de change)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-FIN-017', 'Financial Modeling: Excel VBA (Modélisation financière : VBA Excell)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-FIN-018', 'Statistical Software Packages Applied to Finance (Progiciel Statistique Appliqué à la Finance)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-FIN-019', 'Islamic Finance (Finance Islamique)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-FIN-020', 'Insurance (Assurance)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-FIN-021', 'Business Valuation (Évaluation d''Entreprise)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-FIN-022', 'Financial Risk Management (Gestion des risques financiers)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-FIN-023', 'Derivatives Management (Gestion des produits dérivés)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-FIN-024', 'Financial Engineering (Ingénierie financière)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-FIN-025', 'Bank Management (Gestion bancaire)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-FIN-026', 'Financial Modeling: Python for Finance (Modélisation financière : python pour finance)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-FIN-027', 'FinTech: Big Data, Artificial Intelligence, Blockchain (FINTECH : Big data, Artificial Intelligence, Blockchain)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-FIN-028', 'Leadership') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-FIN-029', 'Research Methodology (Méthodologie de recherche)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-FIN-030', 'Financial Business Plan') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-FIN-031', 'Professional Project: End-of-Studies Internship Report (or supervised professional project, case study and its simulation, or business plan) (Mémoire') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-FIN-032', 'Mandatory 3-Month Internship (Stage obligatoire de 3 mois)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-FIN-033', 'Professional Master''s Thesis Preparation and Defense (Élaboration du Mémoire de master professionnel & Soutenance)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO curriculum (program_id, specialty_id, academic_year, version, description, is_active)
SELECT (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-FIN'), NULL, '2026-2027',
  coalesce((SELECT max(version) FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-FIN')
            AND specialty_id IS NOT DISTINCT FROM NULL AND academic_year = '2026-2027'), 0) + 1,
  'Tronc commun — plan d''études officiel ISB (base de connaissances)', true;
INSERT INTO curriculum_subject (curriculum_id, subject_id, study_year, semester, credits, is_mandatory)
SELECT (SELECT id FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-FIN') AND specialty_id IS NOT DISTINCT FROM NULL AND academic_year = '2026-2027' AND is_active), s.id, v.y, v.sem, v.cr::smallint, v.mand FROM (VALUES
  ('MP-FIN-001', 1, 1, NULL, true),
  ('MP-FIN-002', 1, 1, NULL, true),
  ('MP-FIN-003', 1, 1, NULL, true),
  ('MP-FIN-004', 1, 1, NULL, true),
  ('MP-FIN-005', 1, 1, NULL, true),
  ('MP-FIN-006', 1, 1, NULL, true),
  ('MP-FIN-007', 1, 1, NULL, true),
  ('MP-FIN-008', 1, 1, NULL, true),
  ('MP-FIN-009', 1, 1, NULL, true),
  ('MP-FIN-010', 1, 1, NULL, true),
  ('MP-FIN-011', 1, 2, NULL, true),
  ('MP-FIN-012', 1, 2, NULL, true),
  ('MP-FIN-013', 1, 2, NULL, true),
  ('MP-FIN-014', 1, 2, NULL, true),
  ('MP-FIN-015', 1, 2, NULL, true),
  ('MP-FIN-016', 1, 2, NULL, true),
  ('MP-FIN-017', 1, 2, NULL, true),
  ('MP-FIN-018', 1, 2, NULL, true),
  ('MP-FIN-019', 2, 3, NULL, true),
  ('MP-FIN-020', 2, 3, NULL, true),
  ('MP-FIN-021', 2, 3, NULL, true),
  ('MP-FIN-022', 2, 3, NULL, true),
  ('MP-FIN-023', 2, 3, NULL, true),
  ('MP-FIN-024', 2, 3, NULL, true),
  ('MP-FIN-025', 2, 3, NULL, true),
  ('MP-FIN-026', 2, 3, NULL, true),
  ('MP-FIN-027', 2, 3, NULL, true),
  ('MP-FIN-028', 2, 3, NULL, true),
  ('MP-FIN-029', 2, 3, NULL, true),
  ('MP-FIN-030', 2, 3, NULL, true),
  ('MP-FIN-031', 2, 4, NULL, true),
  ('MP-FIN-032', 2, 4, NULL, true),
  ('MP-FIN-033', 2, 4, NULL, true)
) v(code, y, sem, cr, mand) JOIN subject s ON s.code = v.code;

-- ISB MP-DM ---------------------------------------------------------------------------
INSERT INTO program (institution_id, code, name, description, cycle, duration_years, degree, capacity,
                     teaching_languages, career_outcomes, is_active)
SELECT id, 'MP-DM', 'Mastère Professionnel en Digital Marketing',
       'Industry-Expert Instructors: Approximately 70% of instructors are active digital professionals bringing hands-on field experience into the classroom. AI-Oriented Curriculum: Artificial intelligence is integrated into more than 50% of the course content to prepare students for AI-driven marketing practices. Flexible Pace ("Programme à votre rythme"): Designed so both students and working professionals can study and work simultaneously. International Mobility & Double Diplomas: Opportunities for international mobility and pursuing the second year in France through partner agreements (including Montpellier Business School - MBS and Y-Schools, subject to agreements and eligibility conditions).',
       'master', 2, 'Mastère Professionnel en Digital Marketing', NULL, ARRAY['fr']::text[],
       'Ranked among fast-growing global roles (World Economic Forum, 2025), graduates are prepared for positions such as: Relationship Marketing / CRM Manager ; E-commerce Project Manager ; Brand Manager ; Web Traffic Manager ; SEO & SEA Specialist ; Marketing Automation Specialist ; Growth Marketer (AI-Oriented) ; Social Media Manager', true
FROM institution WHERE code = 'ISB'
ON CONFLICT (institution_id, code) DO UPDATE SET name = EXCLUDED.name, description = EXCLUDED.description,
  cycle = EXCLUDED.cycle, duration_years = EXCLUDED.duration_years, degree = EXCLUDED.degree,
  capacity = NULL, teaching_languages = EXCLUDED.teaching_languages,
  career_outcomes = EXCLUDED.career_outcomes, is_active = true;
UPDATE specialty SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-DM');
UPDATE admission_requirement SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-DM') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE tuition_fee SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-DM') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE payment_plan SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-DM') AND status <> 'archived' AND published_by_id IS NULL;
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-DM'), 'prerequisite', 'prior_diploma', 'Licence ou master en gestion ou en ingénierie (ou diplôme équivalent).', NULL,
  NULL, NULL, true, 1, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-DM'), 'admission', 'skill', 'Maîtrise du français et de l''anglais.', NULL,
  NULL, NULL, true, 2, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-DM'), 'admission', 'entrance_exam', 'Entretien de sélection ; dossier examiné par une commission d''universitaires et de professionnels.', NULL,
  NULL, NULL, true, 3, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-DM'), 'admission', 'document', 'Dossier : CV détaillé, relevés de notes, diplômes, justificatifs d''expériences, de stages et références.', NULL,
  NULL, NULL, true, 4, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-DM'), 'admission', 'other', 'Date limite d''inscription : 1er octobre ; rentrée en octobre.', NULL,
  NULL, NULL, true, 5, 'published', DATE '2026-09-01', now());
UPDATE curriculum SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-DM') AND academic_year = '2026-2027';
INSERT INTO subject (code, name) VALUES ('MP-DM-001', 'Introduction to Digital Marketing (Introduction au Marketing Digital)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-002', 'Branding: Brand Image (Branding : Image de marque)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-003', 'Business English 1 (Anglais des affaires 1)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-004', 'Graphic Design and Animation (Création et animation graphique)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-005', 'E-CRM') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-006', 'Digital Media Planning / Advertising Creation (Media Planning)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-007', 'Direct Marketing and Email Marketing (Marketing direct et emailing)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-008', 'Analysis of Quantitative Tools in Marketing (Analyse des outils quantitatifs en Marketing)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-009', 'International Marketing (Marketing International)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-010', 'Information Systems Design (Conception des systèmes d''information)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-011', 'Algorithm and Data Structure (Algorithme et structure de données)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-012', 'Dashboard (Tableau de bord)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-013', 'Internet and E-commerce Law (Droit d''Internet et de commerce électronique)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-014', 'Digital Marketing Strategy (Stratégie Marketing Digital)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-015', 'Web Mastering Workshop I (Atelier Web mastering 1)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-016', 'Analysis of Digital Consumer Behavior / Marketing Automation (Analyse du comportement du consommateur digital)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-017', 'Business English 2 (Anglais des affaires 2)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-018', 'Website Referencing and Indexing (Référencement et indexation des sites web)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-019', 'Web Analytics and Traffic Management (Web Analytics et traffic management)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-020', 'Mobile Marketing — UX / UI Design (Marketing mobile et IOT)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-021', 'Qualitative Marketing Techniques — Google Ads (Techniques Qualitatives en Marketing — Google Ads)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-022', 'Data Mining and Big Data (Data Mining et Big Data)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-023', 'Viral Marketing and Buzz Marketing (Marketing viral et Buzz Marketing)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-024', 'Social Media Marketing') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-025', 'E-commerce and Electronic Payment (E-commerce et paiement électronique)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-026', 'Web Mastering II Workshop — E-commerce (Atelier Web Mastering II — E-commerce)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-027', 'Project Management (Gestion des projets)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-028', 'Business Games') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-029', 'Business English 3 (Anglais des affaires 3)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-030', 'Mini Project (Mini Projet)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-031', 'Internship Report and Defense (Mémoire et soutenance de stage)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO curriculum (program_id, specialty_id, academic_year, version, description, is_active)
SELECT (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-DM'), NULL, '2026-2027',
  coalesce((SELECT max(version) FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-DM')
            AND specialty_id IS NOT DISTINCT FROM NULL AND academic_year = '2026-2027'), 0) + 1,
  'Tronc commun — plan d''études officiel ISB (base de connaissances)', true;
INSERT INTO curriculum_subject (curriculum_id, subject_id, study_year, semester, credits, is_mandatory)
SELECT (SELECT id FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-DM') AND specialty_id IS NOT DISTINCT FROM NULL AND academic_year = '2026-2027' AND is_active), s.id, v.y, v.sem, v.cr::smallint, v.mand FROM (VALUES
  ('MP-DM-001', 1, 1, NULL, true),
  ('MP-DM-002', 1, 1, NULL, true),
  ('MP-DM-003', 1, 1, NULL, true),
  ('MP-DM-004', 1, 1, NULL, true),
  ('MP-DM-005', 1, 1, NULL, true),
  ('MP-DM-006', 1, 1, NULL, true),
  ('MP-DM-007', 1, 1, NULL, true),
  ('MP-DM-008', 1, 1, NULL, true),
  ('MP-DM-009', 1, 1, NULL, true),
  ('MP-DM-010', 1, 1, NULL, true),
  ('MP-DM-011', 1, 1, NULL, true),
  ('MP-DM-012', 1, 1, NULL, true),
  ('MP-DM-013', 1, 1, NULL, true),
  ('MP-DM-014', 1, 1, NULL, true),
  ('MP-DM-015', 1, 1, NULL, true),
  ('MP-DM-016', 1, 1, NULL, true),
  ('MP-DM-017', 1, 2, NULL, true),
  ('MP-DM-018', 1, 2, NULL, true),
  ('MP-DM-019', 1, 2, NULL, true),
  ('MP-DM-020', 1, 2, NULL, true),
  ('MP-DM-021', 2, 3, NULL, true),
  ('MP-DM-022', 2, 3, NULL, true),
  ('MP-DM-023', 2, 3, NULL, true),
  ('MP-DM-024', 2, 3, NULL, true),
  ('MP-DM-025', 2, 3, NULL, true),
  ('MP-DM-026', 2, 3, NULL, true),
  ('MP-DM-027', 2, 3, NULL, true),
  ('MP-DM-028', 2, 3, NULL, true),
  ('MP-DM-029', 2, 3, NULL, true),
  ('MP-DM-030', 2, 3, NULL, true),
  ('MP-DM-031', 2, 4, NULL, true)
) v(code, y, sem, cr, mand) JOIN subject s ON s.code = v.code;

-- ISB MP-DM-EN ------------------------------------------------------------------------
INSERT INTO program (institution_id, code, name, description, cycle, duration_years, degree, capacity,
                     teaching_languages, career_outcomes, is_active)
SELECT id, 'MP-DM-EN', 'Master''s Degree in Digital Marketing — English Track',
       'The Master''s program in Digital Marketing taught in English at ISB Sfax blends hands-on digital industry expertise with an international outlook, equipping graduates and professionals with strategic and technical digital marketing capabilities. Industry Practitioner Instruction: Taught by experienced digital sector professionals who connect academic concepts directly to current business and market practices. Practical & Technical Digital Coverage: Emphasizes user experience and user interface (UX/UI) design, marketing automation, data mining, mobile marketing, web analytics, and digital media campaign planning. Flexible Study Pace: Supports balancing academic study with professional work or internships. International Mobility & Double Diplomas: Offers opportunities for international mobility and pursuing the second year in France through partner agreements—notably with Montpellier Business School (MBS)—as well as access to ISB''s broader international partner network (including Université Laval, Concordia University, ICD Business School, College of New York, EUW, College de Paris, IFAG, ESAM, Rennes School of Business, EPSI, Altınbaş University, Universiapolis, HEM, The American Business School, IDRAC Business School, Y Schools, CEFAM, STEC, ESC Clermont, Westcliff University, Avila University, and WIS), subject to partner terms and admission criteria.',
       'master', 2, 'Master''s Degree in Digital Marketing', NULL, ARRAY['en']::text[],
       'Prepares graduates for roles in companies locally or internationally as well as freelance or consulting work, including: Head of Digital Strategy ; Digital Strategy Consultant ; Head of Relationship Marketing and Customer Relationship Management (CRM) ; E-Commerce or E-Business Project Manager ; Marketing Automation Specialist ; Web Traffic Manager ; Social Media Manager ; Paid Ads Specialist / SEO & SEA Specialist / Media Planner', true
FROM institution WHERE code = 'ISB'
ON CONFLICT (institution_id, code) DO UPDATE SET name = EXCLUDED.name, description = EXCLUDED.description,
  cycle = EXCLUDED.cycle, duration_years = EXCLUDED.duration_years, degree = EXCLUDED.degree,
  capacity = NULL, teaching_languages = EXCLUDED.teaching_languages,
  career_outcomes = EXCLUDED.career_outcomes, is_active = true;
UPDATE specialty SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-DM-EN');
UPDATE admission_requirement SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-DM-EN') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE tuition_fee SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-DM-EN') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE payment_plan SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-DM-EN') AND status <> 'archived' AND published_by_id IS NULL;
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-DM-EN'), 'prerequisite', 'prior_diploma', 'Licence ou master en gestion ou en ingénierie (ou diplôme équivalent).', NULL,
  NULL, NULL, true, 1, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-DM-EN'), 'admission', 'skill', 'Maîtrise courante du français et de l''anglais.', NULL,
  NULL, NULL, true, 2, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-DM-EN'), 'admission', 'entrance_exam', 'Entretien de sélection ; dossier examiné par une commission d''universitaires et de professionnels.', NULL,
  NULL, NULL, true, 3, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-DM-EN'), 'admission', 'document', 'Dossier : CV détaillé, relevés de notes, diplômes, justificatifs d''expériences, de stages et références.', NULL,
  NULL, NULL, true, 4, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-DM-EN'), 'admission', 'other', 'Date limite d''inscription : 1er octobre ; rentrée en octobre.', NULL,
  NULL, NULL, true, 5, 'published', DATE '2026-09-01', now());
UPDATE curriculum SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-DM-EN') AND academic_year = '2026-2027';
INSERT INTO subject (code, name) VALUES ('MP-DM-EN-001', 'Introduction to Digital Marketing') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-EN-002', 'Branding: Brand Image') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-EN-003', 'Business English 1') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-EN-004', 'Graphic Design and Animation') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-EN-005', 'E-CRM') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-EN-006', 'Digital Media Planning (Advertising Creation)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-EN-007', 'Direct Marketing and Email Marketing') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-EN-008', 'Analysis of Quantitative Tools in Marketing') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-EN-009', 'International Marketing') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-EN-010', 'Information Systems Design') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-EN-011', 'Algorithm and Data Structure') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-EN-012', 'Dashboard') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-EN-013', 'Internet and E-Commerce Law') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-EN-014', 'Digital Marketing Strategy') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-EN-015', 'Web Mastering Workshop I') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-EN-016', 'Analysis of Digital Consumer Behavior (Marketing Automation)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-EN-017', 'Business English 2') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-EN-018', 'Website Referencing and Indexing') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-EN-019', 'Web Analytics and Traffic Management') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-EN-020', 'Mobile Marketing (UX / UI Design)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-EN-021', 'Qualitative Marketing Techniques (Google Ads)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-EN-022', 'Data Mining and Big Data') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-EN-023', 'Viral Marketing and Buzz Marketing') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-EN-024', 'Social Media Marketing') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-EN-025', 'E-Commerce and Electronic Payment') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-EN-026', 'Web Mastering II Workshop (E-Commerce)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-EN-027', 'Project Management') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-EN-028', 'Business Games') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-EN-029', 'Business English 3') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-EN-030', 'Mini Project') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DM-EN-031', 'Internship Report and Defense') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO curriculum (program_id, specialty_id, academic_year, version, description, is_active)
SELECT (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-DM-EN'), NULL, '2026-2027',
  coalesce((SELECT max(version) FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-DM-EN')
            AND specialty_id IS NOT DISTINCT FROM NULL AND academic_year = '2026-2027'), 0) + 1,
  'Tronc commun — plan d''études officiel ISB (base de connaissances)', true;
INSERT INTO curriculum_subject (curriculum_id, subject_id, study_year, semester, credits, is_mandatory)
SELECT (SELECT id FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-DM-EN') AND specialty_id IS NOT DISTINCT FROM NULL AND academic_year = '2026-2027' AND is_active), s.id, v.y, v.sem, v.cr::smallint, v.mand FROM (VALUES
  ('MP-DM-EN-001', 1, 1, NULL, true),
  ('MP-DM-EN-002', 1, 1, NULL, true),
  ('MP-DM-EN-003', 1, 1, NULL, true),
  ('MP-DM-EN-004', 1, 1, NULL, true),
  ('MP-DM-EN-005', 1, 1, NULL, true),
  ('MP-DM-EN-006', 1, 1, NULL, true),
  ('MP-DM-EN-007', 1, 1, NULL, true),
  ('MP-DM-EN-008', 1, 1, NULL, true),
  ('MP-DM-EN-009', 1, 1, NULL, true),
  ('MP-DM-EN-010', 1, 1, NULL, true),
  ('MP-DM-EN-011', 1, 1, NULL, true),
  ('MP-DM-EN-012', 1, 1, NULL, true),
  ('MP-DM-EN-013', 1, 1, NULL, true),
  ('MP-DM-EN-014', 1, 1, NULL, true),
  ('MP-DM-EN-015', 1, 1, NULL, true),
  ('MP-DM-EN-016', 1, 1, NULL, true),
  ('MP-DM-EN-017', 1, 2, NULL, true),
  ('MP-DM-EN-018', 1, 2, NULL, true),
  ('MP-DM-EN-019', 1, 2, NULL, true),
  ('MP-DM-EN-020', 1, 2, NULL, true),
  ('MP-DM-EN-021', 2, 3, NULL, true),
  ('MP-DM-EN-022', 2, 3, NULL, true),
  ('MP-DM-EN-023', 2, 3, NULL, true),
  ('MP-DM-EN-024', 2, 3, NULL, true),
  ('MP-DM-EN-025', 2, 3, NULL, true),
  ('MP-DM-EN-026', 2, 3, NULL, true),
  ('MP-DM-EN-027', 2, 3, NULL, true),
  ('MP-DM-EN-028', 2, 3, NULL, true),
  ('MP-DM-EN-029', 2, 3, NULL, true),
  ('MP-DM-EN-030', 2, 3, NULL, true),
  ('MP-DM-EN-031', 2, 4, NULL, true)
) v(code, y, sem, cr, mand) JOIN subject s ON s.code = v.code;

-- ISB MP-DA ---------------------------------------------------------------------------
INSERT INTO program (institution_id, code, name, description, cycle, duration_years, degree, capacity,
                     teaching_languages, career_outcomes, is_active)
SELECT id, 'MP-DA', 'Master Professionnel Co-construit en Droit des Affaires',
       'Offered through the International School of Law (ISL), the law section of ISB Sfax, this co-constructed professional Master''s program brings together academics, lawyers, legal counsel, chartered accountants, magistrates, and business executives to prepare graduates for legal careers in companies, law firms, banks, and public bodies. Practice-Oriented Legal Training: Emphasizes case studies, role-playing/simulations, group projects, negotiation/arbitration/dispute management simulations, expert seminars, and professional internships. Core Learning Objectives: Master core fields of business law ; Support companies in strategic choices and advise leaders on commercial, financial, and tax operations ; Prevent and manage legal risks ; Conduct negotiations and handle economic disputes ; Understand legal issues in Tunisia and internationally ; Complementary Certifications: Students can prepare for optional certifications (subject to issuing body conditions) in Compliance Management, Data Protection Officer (DPO), LegalTech & AI applied to law, Contract Management, Arbitration & Mediation, and Professional Legal English.',
       'master', 2, 'Master Professionnel en Droit des Affaires', NULL, ARRAY['fr', 'ar', 'en']::text[],
       'Prepares graduates for roles depending on profile and experience (with access to competitive exams or regulated professions such as lawyer or magistrate subject to applicable rules): Corporate Legal Counsel (Juriste d''entreprise) ; Legal Advisor (Conseiller juridique) ; Business Law Consultant (Consultant en droit des affaires) ; Banking Lawyer or Tax Specialist (Juriste bancaire ou fiscaliste) ; Compliance Officer (Chargé de conformité) ; Contract Manager (Gestionnaire de contrats) ; Data Protection Officer (Délégué à la protection des données — DPO) ; With experience: Head of Legal, Regulatory Affairs, Governance, Risk Management, Mediation/Arbitration, or Legal Consulting', true
FROM institution WHERE code = 'ISB'
ON CONFLICT (institution_id, code) DO UPDATE SET name = EXCLUDED.name, description = EXCLUDED.description,
  cycle = EXCLUDED.cycle, duration_years = EXCLUDED.duration_years, degree = EXCLUDED.degree,
  capacity = NULL, teaching_languages = EXCLUDED.teaching_languages,
  career_outcomes = EXCLUDED.career_outcomes, is_active = true;
UPDATE specialty SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-DA');
UPDATE admission_requirement SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-DA') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE tuition_fee SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-DA') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE payment_plan SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-DA') AND status <> 'archived' AND published_by_id IS NULL;
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-DA'), 'prerequisite', 'prior_diploma', 'Entrée en 1re année : licence fondamentale ou appliquée, notamment en gestion, économie, droit privé ou droit public.', NULL,
  NULL, NULL, true, 1, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-DA'), 'prerequisite', 'prior_diploma', 'Entrée en 2e année : avoir validé la 1re année d''un master équivalent (sur étude du dossier).', NULL,
  NULL, NULL, false, 2, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-DA'), 'admission', 'entrance_exam', 'Critères pédagogiques et entretien de sélection (parcours et projet professionnel).', NULL,
  NULL, NULL, true, 3, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-DA'), 'admission', 'other', 'Date limite d''inscription : 1er octobre ; rentrée en octobre.', NULL,
  NULL, NULL, true, 4, 'published', DATE '2026-09-01', now());
UPDATE curriculum SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-DA') AND academic_year = '2026-2027';
INSERT INTO subject (code, name) VALUES ('MP-DA-001', 'Droit commercial I : Les règles communes des sociétés') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DA-002', 'Fiscalité de l''entreprise individuelle') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DA-003', 'Droit pénal des affaires') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DA-004', 'Droit de l''investissement et incitations financières') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DA-005', 'Droit de la propriété intellectuelle') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DA-006', 'Contrôle et contentieux fiscaux') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DA-007', 'Droit du travail') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DA-008', 'Droit du commerce électronique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DA-009', 'Responsabilité professionnelle') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DA-010', 'Anglais des affaires I') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DA-011', 'Droit fiscal des sociétés') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DA-012', 'Droit du marché financier I') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DA-013', 'Droit bancaire I : Institutions bancaires et financières') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DA-014', 'Droit commercial II : SA et SARL') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DA-015', 'Arbitrage commercial') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DA-016', 'Droit de la sécurité sociale') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DA-017', 'Droit de la concurrence') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DA-018', 'Droit du commerce maritime') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DA-019', 'Création d''entreprise') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DA-020', 'Anglais des affaires II') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DA-021', 'Communication Interculturelle (C2I)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DA-022', 'Incitations fiscales à l''investissement') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DA-023', 'Droit du marché financier II') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DA-024', 'Contrats commerciaux spéciaux') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DA-025', 'Droit bancaire II : Les opérations bancaires') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DA-026', 'Droit des procédures collectives') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DA-027', 'Droit des assurances') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DA-028', 'Voies d''exécution') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DA-029', 'Finance islamique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DA-030', 'Gestion des conflits') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DA-031', 'Projet tutoré') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DA-032', 'Stage professionnel') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DA-033', 'Séminaires de méthodologie') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DA-034', 'Mémoire professionnel') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DA-035', 'Projet de Fin d''Études') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MP-DA-036', 'Soutenance devant un jury composé d''universitaires et de professionnels') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO curriculum (program_id, specialty_id, academic_year, version, description, is_active)
SELECT (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-DA'), NULL, '2026-2027',
  coalesce((SELECT max(version) FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-DA')
            AND specialty_id IS NOT DISTINCT FROM NULL AND academic_year = '2026-2027'), 0) + 1,
  'Tronc commun — plan d''études officiel ISB (base de connaissances)', true;
INSERT INTO curriculum_subject (curriculum_id, subject_id, study_year, semester, credits, is_mandatory)
SELECT (SELECT id FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MP-DA') AND specialty_id IS NOT DISTINCT FROM NULL AND academic_year = '2026-2027' AND is_active), s.id, v.y, v.sem, v.cr::smallint, v.mand FROM (VALUES
  ('MP-DA-001', 1, 1, NULL, true),
  ('MP-DA-002', 1, 1, NULL, true),
  ('MP-DA-003', 1, 1, NULL, true),
  ('MP-DA-004', 1, 1, NULL, true),
  ('MP-DA-005', 1, 1, NULL, true),
  ('MP-DA-006', 1, 1, NULL, true),
  ('MP-DA-007', 1, 1, NULL, true),
  ('MP-DA-008', 1, 1, NULL, true),
  ('MP-DA-009', 1, 1, NULL, true),
  ('MP-DA-010', 1, 1, NULL, true),
  ('MP-DA-011', 1, 2, NULL, true),
  ('MP-DA-012', 1, 2, NULL, true),
  ('MP-DA-013', 1, 2, NULL, true),
  ('MP-DA-014', 1, 2, NULL, true),
  ('MP-DA-015', 1, 2, NULL, true),
  ('MP-DA-016', 1, 2, NULL, true),
  ('MP-DA-017', 1, 2, NULL, true),
  ('MP-DA-018', 1, 2, NULL, true),
  ('MP-DA-019', 1, 2, NULL, true),
  ('MP-DA-020', 1, 2, NULL, true),
  ('MP-DA-021', 1, 2, NULL, true),
  ('MP-DA-022', 2, 3, NULL, true),
  ('MP-DA-023', 2, 3, NULL, true),
  ('MP-DA-024', 2, 3, NULL, true),
  ('MP-DA-025', 2, 3, NULL, true),
  ('MP-DA-026', 2, 3, NULL, true),
  ('MP-DA-027', 2, 3, NULL, true),
  ('MP-DA-028', 2, 3, NULL, true),
  ('MP-DA-029', 2, 3, NULL, true),
  ('MP-DA-030', 2, 3, NULL, true),
  ('MP-DA-031', 2, 3, NULL, true),
  ('MP-DA-032', 2, 4, NULL, true),
  ('MP-DA-033', 2, 4, NULL, true),
  ('MP-DA-034', 2, 4, NULL, true),
  ('MP-DA-035', 2, 4, NULL, true),
  ('MP-DA-036', 2, 4, NULL, true)
) v(code, y, sem, cr, mand) JOIN subject s ON s.code = v.code;

-- ISB MBA -----------------------------------------------------------------------------
INSERT INTO program (institution_id, code, name, description, cycle, duration_years, degree, capacity,
                     teaching_languages, career_outcomes, is_active)
SELECT id, 'MBA', 'Master of Business Administration (MBA)',
       'The ISB Master of Business Administration (MBA) is an interactive executive program designed to prepare future leaders and entrepreneurs for a global, technology-driven business environment. Practical & Real-World Learning: Focuses on practical applications and real business challenges aligned with current professional needs. Artificial Intelligence & Smart Tools: Integrates Artificial Intelligence across key business functions to support strategic decision-making, data analysis, automation, and digital innovation. Human Leadership & Mentoring: Keeps human leadership, communication, and decision-making at the core of the program, supported by personalized tutoring and individual project mentoring for participants from diverse academic and professional backgrounds. Matières au programme : Business Foundations, Business English, Business Economics, Financial Accounting, Financial Management, Business Statistics, Marketing Management, Conflict Management and Negotiations, Managerial Accounting, Operations & Supply Chain Management, Management Information Systems, Project Management, Human Resources Management, Change Management & Leadership, Crisis and Risk Management, Marketing Communications, Strategic Management, Global Marketing, Quality Management, Organizational Behavior, Multinational Business Finance, Business Strategy Game, Business Intelligence, Research Methodology, Internship.',
       'master', 2, 'Master of Business Administration', NULL, ARRAY['en']::text[],
       'Graduates can aim for senior management and executive roles in international and multinational companies, including: General Manager ; Administrative and Financial Director ; Senior Banking Executive ; Director in Charge of Information Systems ; Chief Management Controller ; Human Resources Director', true
FROM institution WHERE code = 'ISB'
ON CONFLICT (institution_id, code) DO UPDATE SET name = EXCLUDED.name, description = EXCLUDED.description,
  cycle = EXCLUDED.cycle, duration_years = EXCLUDED.duration_years, degree = EXCLUDED.degree,
  capacity = NULL, teaching_languages = EXCLUDED.teaching_languages,
  career_outcomes = EXCLUDED.career_outcomes, is_active = true;
UPDATE specialty SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MBA');
UPDATE admission_requirement SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MBA') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE tuition_fee SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MBA') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE payment_plan SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MBA') AND status <> 'archived' AND published_by_id IS NULL;
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MBA'), 'prerequisite', 'prior_diploma', 'Licence ou master en gestion ou en ingénierie (ou diplôme équivalent).', NULL,
  NULL, NULL, true, 1, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MBA'), 'admission', 'skill', 'Maîtrise courante du français et de l''anglais.', NULL,
  NULL, NULL, true, 2, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MBA'), 'admission', 'entrance_exam', 'Entretien de sélection ; dossier examiné par une commission d''universitaires et de professionnels.', NULL,
  NULL, NULL, true, 3, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MBA'), 'admission', 'document', 'Dossier : CV détaillé, relevés de notes, diplômes obtenus, expériences, références, stages et tout justificatif utile à la commission.', NULL,
  NULL, NULL, true, 4, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MBA'), 'admission', 'other', 'Date limite d''inscription : 1er octobre ; rentrée en octobre.', NULL,
  NULL, NULL, true, 5, 'published', DATE '2026-09-01', now());
UPDATE curriculum SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MBA') AND academic_year = '2026-2027';

-- ISB MSC-FIN -------------------------------------------------------------------------
INSERT INTO program (institution_id, code, name, description, cycle, duration_years, degree, capacity,
                     teaching_languages, career_outcomes, is_active)
SELECT id, 'MSC-FIN', 'Master of Science in Finance',
       'The Master of Science in Finance at ISB Sfax is a two-year English-taught program that combines theoretical coursework with practical experience supported by industry professionals, including a Digital Finance specialization. Three Core Focus Areas: Corporate financial and tax management ; Financial information and business valuation ; Financial engineering operations ; Financial Problem Analysis & Decision-Making: Trains students to examine financial problems and root causes using structured analytical models, compare solutions, justify choices, and apply financial engineering decision-making tools in English. Practical & Workplace Application: Emphasizes defining action plans, organizing resources, leading teams, running simulation exercises, learning from sector practitioners, and completing an end-of-study internship or professional project. Digital Finance Option: Covers digital developments in the financial sector and their role in corporate finance, including FinTech, Big Data, Artificial Intelligence, and financial modeling tools.',
       'master', 2, 'Master of Science in Finance', NULL, ARRAY['en']::text[],
       'Prepares graduates for roles across corporate finance, banking, financial engineering, risk management, and FinTech, including: Financial Engineer / Financial Engineering Project Manager ; Financial Risk Manager ; Financial Analyst or Credit Analyst ; Portfolio Manager ; Bank Inspector ; Mergers and Acquisitions (M&A) Project Manager ; Financial Auditor ; FinTech Roles or Startup Creation in Financial Technologies ; With experience, progression toward roles such as Financial Director (CFO) or Financial Engineering Manager', true
FROM institution WHERE code = 'ISB'
ON CONFLICT (institution_id, code) DO UPDATE SET name = EXCLUDED.name, description = EXCLUDED.description,
  cycle = EXCLUDED.cycle, duration_years = EXCLUDED.duration_years, degree = EXCLUDED.degree,
  capacity = NULL, teaching_languages = EXCLUDED.teaching_languages,
  career_outcomes = EXCLUDED.career_outcomes, is_active = true;
INSERT INTO specialty (program_id, name, description, is_active) VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MSC-FIN'), 'Digital Finance', NULL, true)
ON CONFLICT (program_id, name) DO UPDATE SET description = coalesce(EXCLUDED.description, specialty.description), is_active = true;
UPDATE specialty SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MSC-FIN') AND name <> ALL(ARRAY['Digital Finance']::text[]);
UPDATE admission_requirement SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MSC-FIN') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE tuition_fee SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MSC-FIN') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE payment_plan SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MSC-FIN') AND status <> 'archived' AND published_by_id IS NULL;
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MSC-FIN'), 'prerequisite', 'prior_diploma', 'Licence ou master en gestion, finance ou comptabilité (ou diplôme équivalent).', NULL,
  NULL, NULL, true, 1, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MSC-FIN'), 'admission', 'entrance_exam', 'Étude du dossier par la commission du master puis entretien de sélection ; décision finale sur la base du dossier et de l''entretien.', NULL,
  NULL, NULL, true, 2, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MSC-FIN'), 'admission', 'other', 'Date limite d''inscription : 1er octobre ; rentrée en octobre.', NULL,
  NULL, NULL, true, 3, 'published', DATE '2026-09-01', now());
UPDATE curriculum SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MSC-FIN') AND academic_year = '2026-2027';
INSERT INTO subject (code, name) VALUES ('MSC-FIN-001', 'Contemporary Economy') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MSC-FIN-002', 'Business Law') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MSC-FIN-003', 'Taxation of Financial Instruments') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MSC-FIN-004', 'Business English 1') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MSC-FIN-005', 'Business Communication 1') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MSC-FIN-006', 'Investment And Financing Decision') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MSC-FIN-007', 'Financial Diagnosis and Cash Management') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MSC-FIN-008', 'Management Control') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MSC-FIN-009', 'Microstructure Market (Market Microstructure)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MSC-FIN-010', 'International Trade Finance') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MSC-FIN-011', 'International Finance') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MSC-FIN-012', 'Portfolio Management') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MSC-FIN-013', 'Stock Market Analysis') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MSC-FIN-014', 'Business English 2') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MSC-FIN-015', 'Business Communication 2') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MSC-FIN-016', 'Foreign Exchange Trading Room Simulation') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MSC-FIN-017', 'Financial Modeling: VBA Excel') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MSC-FIN-018', 'Applied Statistics in Finance') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MSC-FIN-019', 'Islamic Finance') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MSC-FIN-020', 'Insurance') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MSC-FIN-021', 'Company Evaluation') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MSC-FIN-022', 'Financial Risk Management') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MSC-FIN-023', 'Derivatives Management') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MSC-FIN-024', 'Financial Engineering') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MSC-FIN-025', 'Banking Management') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MSC-FIN-026', 'Financial Modeling: Python for Finance') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MSC-FIN-027', 'FinTech: Big Data, Artificial Intelligence, Blockchain') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MSC-FIN-028', 'Leadership') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MSC-FIN-029', 'Research Methodology') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MSC-FIN-030', 'Financial Business Plan') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('MSC-FIN-031', 'End-of-study internship dissertation (internship or professional project)') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO curriculum (program_id, specialty_id, academic_year, version, description, is_active)
SELECT (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MSC-FIN'), NULL, '2026-2027',
  coalesce((SELECT max(version) FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MSC-FIN')
            AND specialty_id IS NOT DISTINCT FROM NULL AND academic_year = '2026-2027'), 0) + 1,
  'Tronc commun — plan d''études officiel ISB (base de connaissances)', true;
INSERT INTO curriculum_subject (curriculum_id, subject_id, study_year, semester, credits, is_mandatory)
SELECT (SELECT id FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = 'ISB' AND p.code = 'MSC-FIN') AND specialty_id IS NOT DISTINCT FROM NULL AND academic_year = '2026-2027' AND is_active), s.id, v.y, v.sem, v.cr::smallint, v.mand FROM (VALUES
  ('MSC-FIN-001', 1, 1, NULL, true),
  ('MSC-FIN-002', 1, 1, NULL, true),
  ('MSC-FIN-003', 1, 1, NULL, true),
  ('MSC-FIN-004', 1, 1, NULL, true),
  ('MSC-FIN-005', 1, 1, NULL, true),
  ('MSC-FIN-006', 1, 1, NULL, true),
  ('MSC-FIN-007', 1, 1, NULL, true),
  ('MSC-FIN-008', 1, 1, NULL, true),
  ('MSC-FIN-009', 1, 1, NULL, true),
  ('MSC-FIN-010', 1, 1, NULL, true),
  ('MSC-FIN-011', 1, 2, NULL, true),
  ('MSC-FIN-012', 1, 2, NULL, true),
  ('MSC-FIN-013', 1, 2, NULL, true),
  ('MSC-FIN-014', 1, 2, NULL, true),
  ('MSC-FIN-015', 1, 2, NULL, true),
  ('MSC-FIN-016', 1, 2, NULL, true),
  ('MSC-FIN-017', 1, 2, NULL, true),
  ('MSC-FIN-018', 1, 2, NULL, true),
  ('MSC-FIN-019', 1, 2, NULL, true),
  ('MSC-FIN-020', 1, 2, NULL, true),
  ('MSC-FIN-021', 1, 2, NULL, true),
  ('MSC-FIN-022', 2, 3, NULL, true),
  ('MSC-FIN-023', 2, 3, NULL, true),
  ('MSC-FIN-024', 2, 3, NULL, true),
  ('MSC-FIN-025', 2, 3, NULL, true),
  ('MSC-FIN-026', 2, 3, NULL, true),
  ('MSC-FIN-027', 2, 3, NULL, true),
  ('MSC-FIN-028', 2, 3, NULL, true),
  ('MSC-FIN-029', 2, 3, NULL, true),
  ('MSC-FIN-030', 2, 3, NULL, true),
  ('MSC-FIN-031', 2, 4, NULL, true)
) v(code, y, sem, cr, mand) JOIN subject s ON s.code = v.code;
