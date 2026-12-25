CREATE TABLE IF NOT EXISTS service_requests (

    unique_key BIGINT NOT NULL,

    complaint_type VARCHAR(100),
    descriptor VARCHAR(150),
    agency VARCHAR(20),
    agency_name VARCHAR(100),
    location_type VARCHAR(100),

    created_date DATETIME NOT NULL,
    closed_date DATETIME NULL,
    due_date DATETIME NULL,
    resolution_action_updated_date DATETIME NULL,

    borough VARCHAR(30),
    incident_zip VARCHAR(5),
    city VARCHAR(50),
    incident_address VARCHAR(150),
    street_name VARCHAR(100),

    latitude DOUBLE NULL,
    longitude DOUBLE NULL,

    community_board VARCHAR(50),
    status VARCHAR(30),
    original_status VARCHAR(30),

    resolution_description TEXT,
    open_data_channel_type VARCHAR(30),

    cross_street_1 VARCHAR(100),
    cross_street_2 VARCHAR(100),
    park_facility_name VARCHAR(100),
    park_borough VARCHAR(30),

    is_closed BOOLEAN NOT NULL,
    resolution_hours DOUBLE NULL,

    created_year SMALLINT,
    created_month TINYINT,
    created_weekday VARCHAR(15),
    created_hour TINYINT,

    invalid_date_order BOOLEAN NOT NULL DEFAULT FALSE,

    PRIMARY KEY (unique_key),

    INDEX idx_complaint_type (complaint_type),
    INDEX idx_agency (agency),
    INDEX idx_borough (borough),
    INDEX idx_status (status),
    INDEX idx_created_date (created_date)

) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
