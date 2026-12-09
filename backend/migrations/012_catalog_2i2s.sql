-- =====================================================================
-- 012 - Catalogue OFFICIEL du 2I2S (Institut International des Sciences de Sante)
--
-- GENERE par scripts/build_official_catalog.py 012 a partir de data/knowledge_base : ne pas
-- modifier a la main ; corriger le script ou les fiches puis regenerer (avant application uniquement).
--
-- * Licence Nationale en Sciences Infirmieres : presentation, debouches, conditions d'admission
--   publiees et plan d'etudes (semestre de chaque matiere) ;
-- * le 2I2S ne publie pas ses frais : aucun montant n'est invente.
-- L'etablissement est cree par la migration 011.
-- Pas de BEGIN/COMMIT : app.db.migrate execute ce fichier dans une transaction.
-- =====================================================================


-- 2I2S LIC-SI --------------------------------------------------------------------------
INSERT INTO program (institution_id, code, name, description, cycle, duration_years, degree, capacity,
                     teaching_languages, career_outcomes, is_active)
SELECT id, 'LIC-SI', 'Licence Nationale en Sciences Infirmières',
       'Former des infirmiers capables d''analyser des situations de santé complexes, de décider et d''agir, seuls et en équipe. Le 2I2S forme des professionnels de santé alignés sur les besoins de la région. 3 ans (6 semestres), formation initiale en présentiel alternant cours théoriques, simulation et stages hospitaliers. Plus de 12 hôpitaux et cliniques partenaires ; ratio de suivi pratique de 1 pour 15. Soins sécuritaires, démarche clinique, communication avec les patients, travail en équipe pluridisciplinaire, technologies de santé, règles éthiques.',
       'bachelor', 3, 'Licence Nationale en Sciences Infirmières', NULL, ARRAY['fr', 'en']::text[],
       'Infirmier(ère) en soins généraux ; milieu hospitalier (services médicaux et chirurgicaux) ; soins communautaires et santé publique ; santé mentale ; gériatrie ; services spécialisés (urgences, soins critiques, bloc opératoire, hémodialyse) ; coordination junior des soins ; structures privées ou ONG sanitaires. Masters en sciences de la santé, infirmier spécialisé, organisation et gestion des soins, santé publique, leadership en santé (universités européennes, canadiennes et allemandes) ; accords de mobilité étudiante bilatéraux.', true
FROM institution WHERE code = '2I2S'
ON CONFLICT (institution_id, code) DO UPDATE SET name = EXCLUDED.name, description = EXCLUDED.description,
  cycle = EXCLUDED.cycle, duration_years = EXCLUDED.duration_years, degree = EXCLUDED.degree,
  capacity = NULL, teaching_languages = EXCLUDED.teaching_languages,
  career_outcomes = EXCLUDED.career_outcomes, is_active = true;
UPDATE specialty SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = '2I2S' AND p.code = 'LIC-SI');
UPDATE admission_requirement SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = '2I2S' AND p.code = 'LIC-SI') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE tuition_fee SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = '2I2S' AND p.code = 'LIC-SI') AND status <> 'archived' AND published_by_id IS NULL;
UPDATE payment_plan SET status = 'archived' WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = '2I2S' AND p.code = 'LIC-SI') AND status <> 'archived' AND published_by_id IS NULL;
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = '2I2S' AND p.code = 'LIC-SI'), 'admission', 'bac_series', 'Baccalauréat Sciences expérimentales, Mathématiques ou Sport ; Lettres sous réserve d''une option ou d''un score en sciences ; baccalauréats internationaux également acceptés.', ARRAY['Sciences expérimentales', 'Mathématiques', 'Sport', 'Lettres']::text[],
  NULL, NULL, true, 1, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = '2I2S' AND p.code = 'LIC-SI'), 'admission', 'entrance_exam', 'Étude du dossier, puis entretien individuel avec l''équipe enseignante sur le projet professionnel et la motivation.', NULL,
  NULL, NULL, true, 2, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = '2I2S' AND p.code = 'LIC-SI'), 'admission', 'document', 'Dossier : copie du baccalauréat (ou attestation de réussite), copie de la carte d''identité ou du passeport, photos d''identité récentes, certificat de capacité médicale (le cas échéant), bulletins des deux dernières années.', NULL,
  NULL, NULL, true, 3, 'published', DATE '2026-09-01', now());
INSERT INTO admission_requirement (program_id, category, kind, description, accepted_bac_series,
  required_program_id, academic_year, is_mandatory, position, status, valid_from, published_at)
VALUES ((SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = '2I2S' AND p.code = 'LIC-SI'), 'admission', 'other', 'Frais de scolarité non publiés : à demander au service des admissions du 2I2S.', NULL,
  NULL, NULL, false, 4, 'published', DATE '2026-09-01', now());
UPDATE curriculum SET is_active = false WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = '2I2S' AND p.code = 'LIC-SI') AND academic_year = '2026-2027';
INSERT INTO subject (code, name) VALUES ('LIC-SI-001', 'Introduction à la discipline infirmière') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-002', 'Déontologie et éthique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-003', 'Soins dans la communauté') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-004', 'Microbiologie') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-005', 'Parasitologie') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-006', 'Immunité') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-007', 'Techniques infirmières 1') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-008', 'Démarche de soins') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-009', 'Anatomie physiologie 1') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-010', 'Droits du patient') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-011', 'Psychologie du développement social') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-012', 'Étudier à l''université') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-013', 'Français') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-014', 'Digital') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-015', 'Anatomie 2') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-016', 'Physiologie 2') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-017', 'Biologie clinique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-018', 'Histologie') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-019', 'Pharmacologie') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-020', 'Soins à la mère et au nouveau-né') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-021', 'Hygiène et environnement') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-022', 'Initiation aux premiers secours') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-023', 'Stages pratiques en médecine-chirurgie') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-024', 'Techniques infirmières 2') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-025', 'Relation d''aide') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-026', 'Sociologie de la santé') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-027', 'Techniques de communication professionnelle') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-028', 'Apprendre à apprendre') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-029', 'Anglais') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-030', 'Soins infirmiers en cardiologie') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-031', 'Soins infirmiers en pneumologie') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-032', 'Pharmacologie 2') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-033', 'Soins infirmiers en neurologie') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-034', 'Soins infirmiers en infectieux') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-035', 'Soins infirmiers en pédiatrie') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-036', 'Stage hospitalier en pédiatrie') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-037', 'Stage hospitalier en médecine-chirurgie 2') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-038', 'Techniques infirmières 3') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-039', 'Médecine du travail et risque professionnel') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-040', 'Soins infirmiers et santé de l''adolescent') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-041', 'Soins infirmiers en endocrinologie et diététique-nutrition') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-042', 'Soins infirmiers en pathologie digestive') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-043', 'Soins infirmiers en situations critiques') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-044', 'Soins infirmiers en uro-néphrologie et hémodialyse') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-045', 'Soins infirmiers en orthopédie') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-046', 'Soins infirmiers en gynéco-obstétrique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-047', 'Stage hospitalier en médecine-chirurgie 3') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-048', 'Raisonnement et jugement clinique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-049', 'Méthodologie de la recherche 1') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-050', 'Leadership, qualité et sécurité des soins') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-051', 'Développement des compétences personnelles et professionnelles') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-052', 'Entrepreneuriat') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-053', 'Soins infirmiers en carcinologie et hématologie') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-054', 'Dermatologie / ORL / Ophtalmologie') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-055', 'Soins infirmiers aux personnes âgées') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-056', 'Soins infirmiers dans la communauté 2') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-057', 'Soins infirmiers en santé mentale') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-058', 'Stage hospitalier en bloc opératoire') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-059', 'Stage hospitalier en situation critique') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-060', 'Méthodologie de la recherche 2') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-061', 'Éducation thérapeutique du patient') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-062', 'Préparation à la vie professionnelle et personal branding') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-063', 'Stage hospitalier d''intégration médico-chirurgicale') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-064', 'Stage en santé communautaire') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-065', 'Stage hospitalier de santé mentale') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-066', 'Stage hospitalier de soins auprès des personnes âgées') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-067', 'Stage en hémodialyse') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO subject (code, name) VALUES ('LIC-SI-068', 'Projet de fin d''études') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;
INSERT INTO curriculum (program_id, specialty_id, academic_year, version, description, is_active)
SELECT (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = '2I2S' AND p.code = 'LIC-SI'), NULL, '2026-2027',
  coalesce((SELECT max(version) FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = '2I2S' AND p.code = 'LIC-SI')
            AND specialty_id IS NOT DISTINCT FROM NULL AND academic_year = '2026-2027'), 0) + 1,
  'Tronc commun — plan d''études officiel 2I2S (base de connaissances)', true;
INSERT INTO curriculum_subject (curriculum_id, subject_id, study_year, semester, credits, is_mandatory)
SELECT (SELECT id FROM curriculum WHERE program_id = (SELECT p.id FROM program p JOIN institution i ON i.id = p.institution_id WHERE i.code = '2I2S' AND p.code = 'LIC-SI') AND specialty_id IS NOT DISTINCT FROM NULL AND academic_year = '2026-2027' AND is_active), s.id, v.y, v.sem, v.cr::smallint, v.mand FROM (VALUES
  ('LIC-SI-001', 1, 1, NULL, true),
  ('LIC-SI-002', 1, 1, NULL, true),
  ('LIC-SI-003', 1, 1, NULL, true),
  ('LIC-SI-004', 1, 1, NULL, true),
  ('LIC-SI-005', 1, 1, NULL, true),
  ('LIC-SI-006', 1, 1, NULL, true),
  ('LIC-SI-007', 1, 1, NULL, true),
  ('LIC-SI-008', 1, 1, NULL, true),
  ('LIC-SI-009', 1, 1, NULL, true),
  ('LIC-SI-010', 1, 1, NULL, true),
  ('LIC-SI-011', 1, 1, NULL, true),
  ('LIC-SI-012', 1, 1, NULL, true),
  ('LIC-SI-013', 1, 1, NULL, true),
  ('LIC-SI-014', 1, 1, NULL, true),
  ('LIC-SI-015', 1, 2, NULL, true),
  ('LIC-SI-016', 1, 2, NULL, true),
  ('LIC-SI-017', 1, 2, NULL, true),
  ('LIC-SI-018', 1, 2, NULL, true),
  ('LIC-SI-019', 1, 2, NULL, true),
  ('LIC-SI-020', 1, 2, NULL, true),
  ('LIC-SI-021', 1, 2, NULL, true),
  ('LIC-SI-022', 1, 2, NULL, true),
  ('LIC-SI-023', 1, 2, NULL, true),
  ('LIC-SI-024', 1, 2, NULL, true),
  ('LIC-SI-025', 1, 2, NULL, true),
  ('LIC-SI-026', 1, 2, NULL, true),
  ('LIC-SI-027', 1, 2, NULL, true),
  ('LIC-SI-028', 1, 2, NULL, true),
  ('LIC-SI-013', 1, 2, NULL, true),
  ('LIC-SI-029', 1, 2, NULL, true),
  ('LIC-SI-030', 2, 3, NULL, true),
  ('LIC-SI-031', 2, 3, NULL, true),
  ('LIC-SI-032', 2, 3, NULL, true),
  ('LIC-SI-033', 2, 3, NULL, true),
  ('LIC-SI-034', 2, 3, NULL, true),
  ('LIC-SI-035', 2, 3, NULL, true),
  ('LIC-SI-036', 2, 3, NULL, true),
  ('LIC-SI-037', 2, 3, NULL, true),
  ('LIC-SI-038', 2, 3, NULL, true),
  ('LIC-SI-039', 2, 3, NULL, true),
  ('LIC-SI-040', 2, 3, NULL, true),
  ('LIC-SI-013', 2, 3, NULL, true),
  ('LIC-SI-029', 2, 3, NULL, true),
  ('LIC-SI-041', 2, 4, NULL, true),
  ('LIC-SI-042', 2, 4, NULL, true),
  ('LIC-SI-043', 2, 4, NULL, true),
  ('LIC-SI-044', 2, 4, NULL, true),
  ('LIC-SI-045', 2, 4, NULL, true),
  ('LIC-SI-046', 2, 4, NULL, true),
  ('LIC-SI-047', 2, 4, NULL, true),
  ('LIC-SI-048', 2, 4, NULL, true),
  ('LIC-SI-049', 2, 4, NULL, true),
  ('LIC-SI-050', 2, 4, NULL, true),
  ('LIC-SI-051', 2, 4, NULL, true),
  ('LIC-SI-029', 2, 4, NULL, true),
  ('LIC-SI-052', 2, 4, NULL, true),
  ('LIC-SI-053', 3, 5, NULL, true),
  ('LIC-SI-054', 3, 5, NULL, true),
  ('LIC-SI-055', 3, 5, NULL, true),
  ('LIC-SI-056', 3, 5, NULL, true),
  ('LIC-SI-057', 3, 5, NULL, true),
  ('LIC-SI-058', 3, 5, NULL, true),
  ('LIC-SI-059', 3, 5, NULL, true),
  ('LIC-SI-060', 3, 5, NULL, true),
  ('LIC-SI-061', 3, 5, NULL, true),
  ('LIC-SI-062', 3, 5, NULL, true),
  ('LIC-SI-052', 3, 5, NULL, true),
  ('LIC-SI-014', 3, 5, NULL, true),
  ('LIC-SI-063', 3, 6, NULL, true),
  ('LIC-SI-064', 3, 6, NULL, true),
  ('LIC-SI-065', 3, 6, NULL, true),
  ('LIC-SI-066', 3, 6, NULL, true),
  ('LIC-SI-067', 3, 6, NULL, true),
  ('LIC-SI-068', 3, 6, NULL, true)
) v(code, y, sem, cr, mand) JOIN subject s ON s.code = v.code;
