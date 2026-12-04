PATIENTS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS patients (
    patient_id INT PRIMARY KEY AUTO_INCREMENT,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(100) NOT NULL UNIQUE,
    phone VARCHAR(20) Not NULL,
    password_hash VARCHAR(255) NOT NULL,
    insurance_plan_code Varchar(20) Null,
    completed_visits INT NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
"""


def create_tables(cursor):
    cursor.execute(PATIENTS_TABLE_SQL)