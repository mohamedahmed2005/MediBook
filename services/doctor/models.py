DOCTORS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS doctors (
    doctor_id INT PRIMARY KEY AUTO_INCREMENT,
    name VARCHAR(100) NOT NULL,
    specialty VARCHAR(50) NOT NULL,
    consultation_fee DECIMAL(10, 2) NOT NULL,
    room VARCHAR(20)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
"""

SLOTS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS slots (
    slot_id INT PRIMARY KEY AUTO_INCREMENT,
    doctor_id INT NOT NULL,
    slot_date DATE NOT NULL,
    start_time TIME NOT NULL,
    status ENUM('AVAILABLE', 'BOOKED') NOT NULL DEFAULT 'AVAILABLE',
    FOREIGN KEY (doctor_id) REFERENCES doctors (doctor_id),
    UNIQUE (doctor_id, slot_date, start_time)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
"""


def create_tables(cursor):
    cursor.execute(DOCTORS_TABLE_SQL)
    cursor.execute(SLOTS_TABLE_SQL)