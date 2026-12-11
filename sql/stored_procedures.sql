-- ============================================================================
-- EduCore - Optional Stored Procedures for Transactional Operations
-- Demonstrates native MySQL transaction management, validation, and row locking.
-- ============================================================================

USE educore_db;

DELIMITER //

-- ----------------------------------------------------------------------------
-- 1. Register a student with course validation and atomic user creation
-- ----------------------------------------------------------------------------
DROP PROCEDURE IF EXISTS sp_register_student_with_user //
CREATE PROCEDURE sp_register_student_with_user(
    IN p_full_name VARCHAR(150),
    IN p_email VARCHAR(255),
    IN p_phone VARCHAR(20),
    IN p_date_of_birth DATE,
    IN p_address TEXT,
    IN p_course_id INT,
    IN p_username VARCHAR(50),
    IN p_password_hash VARCHAR(255),
    OUT p_student_id INT
)
BEGIN
    DECLARE v_course_exists INT DEFAULT 0;

    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    START TRANSACTION;

    SELECT COUNT(*) INTO v_course_exists
    FROM courses
    WHERE course_id = p_course_id
    FOR SHARE;

    IF v_course_exists = 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Assigned course does not exist';
    END IF;

    INSERT INTO students (full_name, email, phone, date_of_birth, address, course_id)
    VALUES (p_full_name, p_email, p_phone, p_date_of_birth, p_address, p_course_id);

    SET p_student_id = LAST_INSERT_ID();

    IF p_username IS NOT NULL AND p_password_hash IS NOT NULL THEN
        INSERT INTO users (username, email, password_hash, role, student_id, is_active)
        VALUES (p_username, p_email, p_password_hash, 'student', p_student_id, 1);
    END IF;

    COMMIT;
END //

-- ----------------------------------------------------------------------------
-- 2. Reassign a student to another course safely with row locking
-- ----------------------------------------------------------------------------
DROP PROCEDURE IF EXISTS sp_reassign_student_course //
CREATE PROCEDURE sp_reassign_student_course(
    IN p_student_id INT,
    IN p_new_course_id INT
)
BEGIN
    DECLARE v_student_exists INT DEFAULT 0;
    DECLARE v_course_exists INT DEFAULT 0;

    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    START TRANSACTION;

    SELECT COUNT(*) INTO v_student_exists
    FROM students
    WHERE student_id = p_student_id
    FOR UPDATE;

    IF v_student_exists = 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Student not found';
    END IF;

    SELECT COUNT(*) INTO v_course_exists
    FROM courses
    WHERE course_id = p_new_course_id
    FOR SHARE;

    IF v_course_exists = 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Target course does not exist';
    END IF;

    UPDATE students
    SET course_id = p_new_course_id,
        updated_at = CURRENT_TIMESTAMP
    WHERE student_id = p_student_id;

    COMMIT;
END //

-- ----------------------------------------------------------------------------
-- 3. Safely delete a student without affecting their course or other students
-- ----------------------------------------------------------------------------
DROP PROCEDURE IF EXISTS sp_delete_student_safely //
CREATE PROCEDURE sp_delete_student_safely(
    IN p_student_id INT
)
BEGIN
    DECLARE v_rows_affected INT DEFAULT 0;

    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    START TRANSACTION;

    DELETE FROM users WHERE student_id = p_student_id;
    DELETE FROM students WHERE student_id = p_student_id;

    SET v_rows_affected = ROW_COUNT();
    IF v_rows_affected = 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Student not found';
    END IF;

    COMMIT;
END //

DELIMITER ;
