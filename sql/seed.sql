-- ============================================================================
-- EduCore - Sample Seed Data
-- Note: Generate real bcrypt hashes before inserting user accounts manually,
-- or use the FastAPI endpoints / CLI seeding script.
-- ============================================================================

USE educore_db;

INSERT INTO courses (course_name, course_code, course_duration, duration_unit, description)
VALUES
    ('Backend Engineering with Python & FastAPI', 'CS-BE-101', 6, 'months', 'Production REST APIs, SQLAlchemy ORM, MySQL, JWT auth, and testing.'),
    ('Relational Database Architecture', 'DB-SQL-201', 12, 'weeks', 'Normalization, indexing, query optimization, and ACID transactions.'),
    ('Cloud Native Microservices', 'CLD-MS-301', 4, 'months', 'Containerized services, observability, and distributed systems.')
ON DUPLICATE KEY UPDATE
    course_name = VALUES(course_name);
