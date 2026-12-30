-- PostgreSQL schema, generated from backend/db.py
CREATE TABLE employers (
	employer_id VARCHAR NOT NULL, 
	employer_name VARCHAR NOT NULL, 
	employer_type VARCHAR, 
	industry VARCHAR, 
	subcategory VARCHAR, 
	city VARCHAR, 
	state VARCHAR, 
	official_website VARCHAR, 
	careers_url VARCHAR, 
	ats_provider VARCHAR, 
	ats_config JSON, 
	research_focus TEXT, 
	departments TEXT, 
	overview TEXT, 
	link_checked BOOLEAN, 
	last_checked VARCHAR, 
	search_status VARCHAR, 
	search_note TEXT, 
	record JSON, 
	PRIMARY KEY (employer_id)
);
CREATE INDEX ix_employers_employer_type ON employers (employer_type);
CREATE INDEX ix_employers_search_status ON employers (search_status);
CREATE INDEX ix_employers_state ON employers (state);
CREATE TABLE refresh_runs (
	id SERIAL NOT NULL, 
	started VARCHAR, 
	finished VARCHAR, 
	employers_checked INTEGER, 
	"new" INTEGER, 
	closed INTEGER, 
	failed INTEGER, 
	PRIMARY KEY (id)
);
CREATE TABLE jobs (
	job_id VARCHAR NOT NULL, 
	employer_id VARCHAR NOT NULL, 
	official_job_id VARCHAR NOT NULL, 
	official_job_title VARCHAR NOT NULL, 
	job_description TEXT, 
	responsibilities JSON, 
	qualifications JSON, 
	primary_category VARCHAR, 
	secondary_categories JSON, 
	specialization JSON, 
	city VARCHAR, 
	state VARCHAR, 
	latitude FLOAT, 
	longitude FLOAT, 
	salary_min INTEGER, 
	salary_max INTEGER, 
	salary_type VARCHAR, 
	seniority VARCHAR, 
	education JSON, 
	work_arrangement VARCHAR, 
	employment_type VARCHAR, 
	visa_information JSON, 
	date_posted VARCHAR, 
	application_deadline VARCHAR, 
	official_application_url TEXT NOT NULL, 
	verification_status VARCHAR, 
	first_seen VARCHAR, 
	last_verified VARCHAR, 
	date_closed VARCHAR, 
	match_score INTEGER, 
	record JSON NOT NULL, 
	PRIMARY KEY (job_id), 
	CONSTRAINT uq_employer_official_job UNIQUE (employer_id, official_job_id), 
	FOREIGN KEY(employer_id) REFERENCES employers (employer_id)
);
CREATE INDEX ix_jobs_employer_id ON jobs (employer_id);
CREATE INDEX ix_jobs_primary_category ON jobs (primary_category);
CREATE INDEX ix_jobs_state ON jobs (state);
CREATE INDEX ix_jobs_verification_status ON jobs (verification_status);
CREATE TABLE search_history (
	id SERIAL NOT NULL, 
	employer_id VARCHAR, 
	search_timestamp VARCHAR, 
	search_result_count INTEGER, 
	search_success BOOLEAN, 
	errors TEXT, 
	notes TEXT, 
	PRIMARY KEY (id), 
	FOREIGN KEY(employer_id) REFERENCES employers (employer_id)
);
CREATE INDEX ix_search_history_employer_id ON search_history (employer_id);
CREATE TABLE job_skills (
	job_id VARCHAR NOT NULL, 
	skill_name VARCHAR NOT NULL, 
	skill_category VARCHAR, 
	PRIMARY KEY (job_id, skill_name), 
	FOREIGN KEY(job_id) REFERENCES jobs (job_id) ON DELETE CASCADE
);
