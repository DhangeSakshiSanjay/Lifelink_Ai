import os, json
from flask import Flask
from flask_login import LoginManager
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from .config import Config
from .models import db, User, Match, DonationRequest, Notification

login_manager = LoginManager()
limiter = Limiter(key_func=get_remote_address, storage_uri="memory://")


def _migrate_sqlite_columns():
    """Small idempotent migration for projects upgraded from the supplied codebase."""
    from sqlalchemy import text, inspect
    inspector = inspect(db.engine)
    additions = {
        'donor': [
            ('medical_report_file', 'VARCHAR(255)'),
            ('medical_report_summary', 'TEXT'),
            ('weight', 'FLOAT DEFAULT 65.0'),
            ('medical_approval', "VARCHAR(10) DEFAULT 'Yes'"),
            ('organ_health_score', 'FLOAT DEFAULT 0.85'),
            ('organ_condition_alert', "VARCHAR(20) DEFAULT 'Normal'"),
        ],
        'recipient': [
            ('medical_report_file', 'VARCHAR(255)'),
            ('medical_report_summary', 'TEXT'),
            ('weight', 'FLOAT DEFAULT 65.0'),
            ('bmi', 'FLOAT DEFAULT 22.7'),
            ('diagnosis_result', "VARCHAR(40) DEFAULT 'CKD Stage 5'"),
            ('biological_markers', 'FLOAT DEFAULT 3.5'),
        ],
        'user_profile': [
            ('locked_until', 'DATETIME'),
            ('specialization', 'VARCHAR(160)'),
            ('qualifications', 'VARCHAR(255)'),
            ('identity_document_file', 'VARCHAR(255)'),
            ('professional_certificate_file', 'VARCHAR(255)'),
            ('verified_by', 'INTEGER'),
            ('verification_decision', 'VARCHAR(40)'),
            ('verified_at', 'DATETIME'),
            ('verification_remarks', 'TEXT'),
        ],
        'match': [
            ('workflow_state', 'VARCHAR(40)'),
            ('ml_score', 'FLOAT'),
            ('confidence', 'FLOAT'),
            ('priority_score', 'FLOAT'),
            ('risk_level', 'VARCHAR(20)'),
            ('match_breakdown', 'TEXT'),
            ('doctor_id', 'INTEGER'),
            ('doctor_decision', 'VARCHAR(20)'),
            ('doctor_reason', 'TEXT'),
            ('doctor_decided_at', 'DATETIME'),
            ('hospital_id', 'INTEGER'),
            ('hospital_decision', 'VARCHAR(20)'),
            ('hospital_reason', 'TEXT'),
            ('hospital_decided_at', 'DATETIME'),
            ('admin_verified_by', 'INTEGER'),
            ('admin_verified_at', 'DATETIME'),
            ('admin_reason', 'TEXT'),
            ('completed_at', 'DATETIME'),
        ],
        'transport': [
            ('source_hospital_id', 'INTEGER'),
            ('dest_hospital_id', 'INTEGER'),
            ('source_lat', 'FLOAT'),
            ('source_lon', 'FLOAT'),
            ('dest_lat', 'FLOAT'),
            ('dest_lon', 'FLOAT'),
            ('estimated_minutes', 'FLOAT'),
            ('max_allowed_minutes', 'FLOAT'),
            ('remaining_minutes', 'FLOAT'),
            ('feasible', 'BOOLEAN'),
            ('traffic_condition', 'VARCHAR(30)'),
            ('departure_at', 'DATETIME'),
            ('eta_at', 'DATETIME'),
            ('actual_arrival_at', 'DATETIME'),
            ('transport_provider', 'VARCHAR(160)'),
            ('transport_mode', 'VARCHAR(40)'),
            ('route_risk', 'FLOAT'),
            ('notes', 'TEXT'),
            ('alternatives', 'TEXT'),
            ('selected_route_index', 'INTEGER DEFAULT 0'),
            ('selected_route_label', 'VARCHAR(160)'),
            ('routing_source', "VARCHAR(40) DEFAULT 'A_STAR_FALLBACK'"),
            ('is_live_traffic', 'BOOLEAN DEFAULT 0'),
            ('route_blocked', 'BOOLEAN DEFAULT 0'),
            ('blocked_reason', 'VARCHAR(255)'),
            ('current_lat', 'FLOAT'),
            ('current_lon', 'FLOAT'),
            ('gps_source', "VARCHAR(40) DEFAULT 'NOT_STARTED'"),
            ('last_gps_at', 'DATETIME'),
            ('progress_pct', 'FLOAT DEFAULT 0.0'),
            ('vehicle_id', 'VARCHAR(60)'),
            ('driver_name', 'VARCHAR(120)'),
            ('delivered_at', 'DATETIME'),
            ('delivery_confirmed_by', 'INTEGER'),
            ('delivery_notes', 'TEXT'),
        ],
        'hospital_capability': [
            ('hospital_name', 'VARCHAR(160)'),
            ('address', 'VARCHAR(255)'),
            ('city', 'VARCHAR(80)'),
            ('latitude', 'FLOAT'),
            ('longitude', 'FLOAT'),
            ('is_verified', 'BOOLEAN DEFAULT 1'),
        ],
    }
    for table, cols in additions.items():
        if not inspector.has_table(table):
            continue
        existing = {c['name'] for c in inspect(db.engine).get_columns(table)}
        for name, typ in cols:
            if name not in existing:
                db.session.execute(text(f'ALTER TABLE {table} ADD COLUMN {name} {typ}'))
    db.session.commit()


def safe_fromjson(val):
    if not val:
        return []
    if isinstance(val, (list, tuple)):
        return val
    try:
        return json.loads(val)
    except Exception:
        return [str(val)]


def create_app(test_config=None):
    from .routes import bp, admin_seed
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)
    app.jinja_env.filters['fromjson'] = safe_fromjson
    def mask_sensitive_id(val):
        text = str(val or '').strip()
        if not text:
            return 'Not provided'
        if len(text) <= 4:
            return '*' * len(text)
        return '*' * (len(text) - 4) + text[-4:]
    app.jinja_env.filters['mask_id'] = mask_sensitive_id
    os.makedirs(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'instance'), exist_ok=True)
    db.init_app(app)
    login_manager.init_app(app)
    limiter.init_app(app)
    login_manager.login_view = 'main.login'
    app.register_blueprint(bp)

    @login_manager.user_loader
    def load_user(uid):
        return User.query.get(int(uid))

    with app.app_context():
        db.create_all()
        _migrate_sqlite_columns()
        for m in Match.query.filter((Match.workflow_state == None) | (Match.workflow_state == '')).all():
            if m.status == 'Recommended':
                m.workflow_state = 'DOCTOR_PENDING'
            elif m.status in ('Approved', 'Doctor Approved'):
                m.workflow_state = 'HOSPITAL_PENDING'
            elif 'Rejected' in (m.status or ''):
                m.workflow_state = 'DOCTOR_REJECTED'
            else:
                m.workflow_state = 'DOCTOR_PENDING'
        db.session.commit()
        admin_seed()
    return app
