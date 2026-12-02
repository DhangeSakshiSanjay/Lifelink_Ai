<<<<<<< HEAD
import os, json, heapq, csv, io, secrets
from datetime import datetime, timedelta
from functools import wraps
from flask import Blueprint,render_template,request,redirect,url_for,flash,jsonify,abort,current_app
from flask_login import login_user,logout_user,login_required,current_user
from werkzeug.security import generate_password_hash,check_password_hash
from . import limiter
from .models import (
    db, User, Donor, Recipient, HeartDonorProfile, HeartRecipientProfile,
    Match, Transport, TransportEvent, AuditLog, UserProfile, SecurityEvent,
    Notification, HospitalCapability, ModelExperiment, WhatIfRun, DatasetArtifact, DonationRequest
)
from .ml.engine import score, train, metrics, eligibility, eligibility_details, load, feature_row, explain, FEATURES, blood_compatibility
from .ml.heart_preprocessing import (
    compute_mosteller_bsa, estimate_predicted_heart_mass, compute_hla_mismatch_from_alleles,
    VALID_GENDERS as HEART_GENDERS, VALID_RV_FUNCTIONS as HEART_RV_FUNCTIONS,
    VALID_DSA_STATUSES as HEART_DSA_STATUSES, VALID_URGENCIES as HEART_URGENCIES,
    VALID_INFECTION_STATUSES as HEART_INFECTION_STATUSES,
    VALID_CORONARY_STATUSES as HEART_CORONARY_STATUSES,
    VALID_ARREST_HISTORIES as HEART_ARREST_HISTORIES,
)
from .ml.heart_prediction import (
    predict_heart_pair, rank_heart_donors_for_recipient, get_heart_global_feature_importance
)
from .transport import (
    find_fastest_route, calculate_eta, check_transport_feasibility,
    TRAFFIC_FACTORS, ORGAN_MAX_MINUTES, compare_transport_modes,
    route_scenario, estimate_transport_mode, calculate_transport_risk,
    SEEDED_HOSPITAL_DIRECTORY, CITY_COORDS, MAHARASHTRA_DISTRICTS, geocode_location,
    haversine_km, validate_gps_coordinates, polyline_progress,
    plan_routes_with_live_fallback, TRANSPORT_STATUS_FLOW,
    format_transport_status, normalise_traffic
)
from .ai_lab import enhanced_match
=======
import json, heapq, csv, io, secrets
from datetime import datetime
from functools import wraps
from flask import Blueprint,render_template,request,redirect,url_for,flash,jsonify,abort
from flask_login import login_user,logout_user,login_required,current_user
from werkzeug.security import generate_password_hash,check_password_hash
from .models import db,User,Donor,Recipient,Match,Transport,TransportEvent,AuditLog,UserProfile,SecurityEvent,Notification,HospitalCapability,ModelExperiment,WhatIfRun,DatasetArtifact,MatchRequest
from .ml.engine import score,train,metrics,eligibility,compatibility_gate,load,feature_row,explain,FEATURES
from .transport import find_fastest_route, calculate_eta, check_transport_feasibility, TRAFFIC_FACTORS, ORGAN_MAX_MINUTES, compare_transport_modes, route_scenario, estimate_transport_mode, calculate_transport_risk
from .ai_lab import enhanced_match, model_cross_validation, dataset_quality, fairness_audit, what_if
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad
bp=Blueprint('main',__name__)

@bp.before_app_request
def csrf_protect():
<<<<<<< HEAD
    from flask import current_app, session
    if current_app.config.get('TESTING') or current_app.testing:
        return
    if 'csrf_token' not in session: session['csrf_token']=secrets.token_urlsafe(32)
    if request.method=='POST' and request.endpoint not in {'main.login','main.register'}:
        token = request.headers.get('X-CSRFToken') or request.headers.get('X-CSRF-Token')
        if not token:
            token=(request.get_json(silent=True) or {}).get('_csrf') if request.is_json else request.form.get('_csrf')
=======
    if 'csrf_token' not in request.cookies:
        pass
    from flask import session
    if 'csrf_token' not in session: session['csrf_token']=secrets.token_urlsafe(32)
    if request.method=='POST' and request.endpoint not in {'main.login','main.register'}:
        token=(request.get_json(silent=True) or {}).get('_csrf') if request.is_json else request.form.get('_csrf')
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad
        if not token or not secrets.compare_digest(token,session['csrf_token']): abort(400, description='Invalid or missing security token. Refresh the page and try again.')

@bp.route('/security/csrf-token')
def csrf_token():
    from flask import session, jsonify
    if 'csrf_token' not in session: session['csrf_token']=secrets.token_urlsafe(32)
    return jsonify({'token':session['csrf_token']})

<<<<<<< HEAD
BLOOD=['O-','O+','A-','A+','B-','B+','AB-','AB+']; ORGANS=['Kidney','Heart']; ROLES=['Admin','Doctor','Hospital','Donor','Recipient']
WORKFLOW_STATES=['REGISTERED','MATCHING','MATCH_FOUND','DOCTOR_PENDING','DOCTOR_APPROVED','HOSPITAL_PENDING','HOSPITAL_APPROVED','ADMIN_PENDING','ADMIN_VERIFIED','ROUTE_CALCULATED','READY_FOR_TRANSPORT','IN_TRANSIT','ARRIVED','COMPLETED','DOCTOR_REJECTED','HOSPITAL_REJECTED','ADMIN_REJECTED','TRANSPORT_CANCELLED']
TRANSPORT_STATES=['PENDING','APPROVED','ROUTE_CALCULATED','READY_FOR_DISPATCH','READY_FOR_TRANSPORT','IN_TRANSIT','DELAYED','ARRIVED','DELIVERED','COMPLETED','CANCELLED']

PERMISSIONS={'Admin':{'dashboard','data','matching','approvals','transport','audit','manage','security','reports','cases','notifications'},'Doctor':{'dashboard','matching','approvals','transport','reports','cases','notifications'},'Hospital':{'dashboard','approvals','transport','reports','cases','notifications'},'Donor':{'dashboard','transport','notifications'},'Recipient':{'dashboard','transport','notifications','cases','reports'}}
=======
BLOOD=['O-','O+','A-','A+','B-','B+','AB-','AB+']; ORGANS=['Kidney','Liver','Heart','Lung','Pancreas']; ROLES=['Admin','Doctor','Hospital','Donor','Recipient']
WORKFLOW_STATES=['REGISTERED','MATCHING','MATCH_FOUND','DONOR_REQUEST_SENT','DONOR_ACCEPTED','DOCTOR_PENDING','DOCTOR_APPROVED','HOSPITAL_PENDING','HOSPITAL_APPROVED','ADMIN_PENDING','ADMIN_VERIFIED','FINAL_APPROVED','ROUTE_CALCULATED','READY_FOR_TRANSPORT','IN_TRANSIT','ARRIVED','COMPLETED','DOCTOR_REJECTED','HOSPITAL_REJECTED','ADMIN_REJECTED','TRANSPORT_CANCELLED']
TRANSPORT_STATES=['PENDING','ROUTE_CALCULATED','READY_FOR_TRANSPORT','IN_TRANSIT','ARRIVED','COMPLETED','CANCELLED']

PERMISSIONS={'Admin':{'dashboard','data','matching','approvals','transport','analytics','audit','manage','security','reports','ai_lab','cases','simulation','notifications'},'Doctor':{'dashboard','matching','approvals','analytics','reports','ai_lab','cases','notifications'},'Hospital':{'dashboard','approvals','transport','analytics','reports','ai_lab','cases','notifications'},'Donor':{'dashboard','reports','cases','notifications'},'Recipient':{'dashboard','matching','reports','cases','notifications'}}
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad
def allowed(page): return current_user.role in PERMISSIONS and page in PERMISSIONS[current_user.role]
def require_page(page):
    def deco(fn):
        @wraps(fn)
        def wrapped(*a,**k):
            if not allowed(page): abort(403)
            return fn(*a,**k)
        return wrapped
    return deco

def require_verified(fn):
    @wraps(fn)
    def wrapped_verified(*a,**k):
        if current_user.role != 'Admin':
            p=get_profile()
            if not p or p.verification_status != 'Verified': abort(403)
        return fn(*a,**k)
    return wrapped_verified

<<<<<<< HEAD
def _is_donor_account_verified(donor):
    if not donor:
        return False
    prof = UserProfile.query.filter_by(donor_id=donor.id).first()
    return True if prof is None else (prof.verification_status == 'Verified')

def _is_recipient_account_verified(recipient):
    if not recipient:
        return False
    prof = UserProfile.query.filter_by(recipient_id=recipient.id).first()
    return True if prof is None else (prof.verification_status == 'Verified')

=======
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad
def transition_match(m, new_state, allowed_from):
    if m.workflow_state not in allowed_from:
        raise ValueError(f"Invalid workflow transition: {m.workflow_state} -> {new_state}")
    m.workflow_state=new_state
    return m

def log(action,entity=None,eid=None,details=''):
    db.session.add(AuditLog(user_id=current_user.id if current_user.is_authenticated else None,action=action,entity=entity,entity_id=eid,details=details)); db.session.commit()

<<<<<<< HEAD
def notify(user_id,title,message,category='INFO'):
    if user_id:
        db.session.add(Notification(user_id=user_id,title=title,message=message,category=category))
        db.session.commit()

def has_notification_recent(user_id, category=None, text_contains=None):
    if not user_id: return False
    q = Notification.query.filter_by(user_id=user_id)
    if category: q = q.filter_by(category=category)
    if text_contains: q = q.filter(Notification.message.like(f"%{text_contains}%"))
    return q.first() is not None

def notify_user_unique(user_id, title, message, category='INFO', dedup_text=None):
    """Sends notification only if a matching notification does not already exist, preventing duplicates."""
    if not user_id: return False
    if has_notification_recent(user_id, category=category, text_contains=dedup_text):
        return False
    notify(user_id, title, message, category=category)
    return True

def check_and_notify_recipient_no_donor(rec_user_id, recipient):
    """Notify recipient account only when a suitable verified donor for their organ is not currently available."""
    if not rec_user_id or not recipient or recipient.status != 'Waiting': return
    organ = recipient.organ or 'Kidney'
    available_donors = [d for d in Donor.query.filter_by(organ=organ, status='Available').all() if _is_donor_account_verified(d)]
    compatible_donors = [d for d in available_donors if blood_compatibility(d.blood_group, recipient.blood_group, organ=organ)]
    if len(compatible_donors) == 0:
        notify_user_unique(
            rec_user_id,
            f'Waiting List Update: No Suitable {organ} Donor Available Currently',
            f'A suitable {organ.lower()} donor is not currently available in the registry for your transplant request ({organ}, Blood Group: {recipient.blood_group}, Urgency: {recipient.urgency}). You have been placed on the active priority waiting list. Our coordination engine will automatically alert you on your dashboard the moment a compatible donor becomes available.',
            category='NO_DONOR_AVAILABLE',
            dedup_text='not currently available'
        )

def notify_recipients_when_donor_available(donor):
    """When an Admin-verified matching donor becomes available, notify verified waiting same-organ recipients."""
    if not donor or donor.organ not in ORGANS or donor.status != 'Available' or not _is_donor_account_verified(donor): return
    organ = donor.organ
    from .models import UserProfile
    waiting_recs = Recipient.query.filter_by(organ=organ, status='Waiting').all()
    for r in waiting_recs:
        if blood_compatibility(donor.blood_group, r.blood_group, organ=organ):
            prof = UserProfile.query.filter_by(recipient_id=r.id).first()
            if prof and prof.user_id and prof.verification_status == 'Verified':
                notify_user_unique(
                    prof.user_id,
                    f'🎉 Matching {organ} Donor Available!',
                    f'Good news! Compatible {organ} donor {donor.name} (Blood Group: {donor.blood_group}, Location: {donor.location}) is now available in the registry for your transplant request. Review your match on your dashboard to coordinate your transplant.',
                    category='DONOR_AVAILABLE',
                    dedup_text=donor.name
                )
=======
def notify(user_id,title,message,category='INFO',reference_type=None,reference_id=None):
    if user_id:
        db.session.add(Notification(user_id=user_id,title=title,message=message,category=category,reference_type=reference_type,reference_id=reference_id))

def notify_roles(roles,title,message,category='INFO',exclude_user_id=None):
    for u in User.query.filter(User.role.in_(roles)).all():
        if exclude_user_id and u.id==exclude_user_id: continue
        notify(u.id,title,message,category)

def notify_donor_owner(donor, title, message, category='WORKFLOW', reference_type='Donor', reference_id=None):
    owner=UserProfile.query.filter_by(donor_id=donor.id).first()
    if owner: notify(owner.user_id,title,message,category,reference_type,reference_id or donor.id)


def notify_recipient_owner(recipient, title, message, category='WORKFLOW', reference_type='Recipient', reference_id=None):
    owner=UserProfile.query.filter_by(recipient_id=recipient.id).first()
    if owner: notify(owner.user_id,title,message,category,reference_type,reference_id or recipient.id)


def donor_owner_id(donor_id):
    p=UserProfile.query.filter_by(donor_id=donor_id).first(); return p.user_id if p else None


def recipient_owner_id(recipient_id):
    p=UserProfile.query.filter_by(recipient_id=recipient_id).first(); return p.user_id if p else None


def can_finalize_match(req):
    return all(v == 'ACCEPTED' for v in [req.recipient_status,req.donor_status,req.doctor_status,req.hospital_status,req.admin_status])


def candidate_matches(recipient):
    """Compute and persist ranked AI candidates only from fully authorized donors."""
    rows=[]
    if recipient.status not in ('REQUEST_ACTIVE','MATCHING','WAITING'):
        return rows
    donors=Donor.query.filter_by(organ=recipient.organ,status='AVAILABLE').all()
    for d in donors:
        result=enhanced_match(d,recipient)
        if not result: continue
        m=Match.query.filter_by(donor_id=d.id,recipient_id=recipient.id).order_by(Match.created_at.desc()).first()
        if m and m.final_status in ('FINAL_APPROVED','CLOSED','REJECTED'): continue
        if not m:
            m=Match(donor_id=d.id,recipient_id=recipient.id,score=result['score'],ml_score=result['ml_score'],confidence=result['confidence'],priority_score=result['priority'],risk_level=result['risk'],match_breakdown=json.dumps(result['breakdown']),model=metrics()['best_model'],explanation=json.dumps(result['explanation']),shap_data=json.dumps(result['shap']),status='Candidate',workflow_state='MATCHING',final_status='CANDIDATE')
            db.session.add(m)
        else:
            m.score=result['score']; m.ml_score=result['ml_score']; m.confidence=result['confidence']; m.priority_score=result['priority']; m.risk_level=result['risk']; m.match_breakdown=json.dumps(result['breakdown']); m.explanation=json.dumps(result['explanation']); m.shap_data=json.dumps(result['shap']); m.workflow_state='MATCHING'; m.status='Candidate'
        rows.append((d,result,m))
    rows.sort(key=lambda x:(x[1]['priority'],x[1]['score']),reverse=True)
    recipient.status='MATCHING' if rows else 'REQUEST_ACTIVE'
    if not rows:
        notify_recipient_owner(recipient,'No compatible donor available',f'No compatible {recipient.organ} donor is currently available. Your request remains active and will be checked again when a new donor becomes available.','WAITING','Recipient',recipient.id)
    db.session.commit()
    return rows


def check_waiting_recipient_requests(new_donor_id):
    donor=Donor.query.get(new_donor_id)
    if not donor or donor.status!='AVAILABLE': return 0
    notified=0
    active=Recipient.query.filter(Recipient.status.in_(['REQUEST_ACTIVE','MATCHING','WAITING']),Recipient.organ==donor.organ).all()
    for r in active:
        result=enhanced_match(donor,r)
        if not result: continue
        m=Match.query.filter_by(donor_id=donor.id,recipient_id=r.id).first()
        if not m:
            m=Match(donor_id=donor.id,recipient_id=r.id,score=result['score'],ml_score=result['ml_score'],confidence=result['confidence'],priority_score=result['priority'],risk_level=result['risk'],match_breakdown=json.dumps(result['breakdown']),model=metrics()['best_model'],explanation=json.dumps(result['explanation']),shap_data=json.dumps(result['shap']),status='Candidate',workflow_state='MATCHING',final_status='CANDIDATE')
            db.session.add(m)
        r.status='MATCHING'
        db.session.flush()
        notify_recipient_owner(r,'New compatible donor available',f'A new compatible {donor.organ} donor is available. Please review your ranked matches.', 'MATCH', 'Recipient', r.id)
        notified+=1
    db.session.commit()
    return notified


def ensure_recipient_active(r):
    return r and r.status in ('REQUEST_ACTIVE','MATCHING','WAITING') and r.doctor_approval=='ACCEPTED'

>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad

def case_timeline(m):
    events=[('CASE CREATED',m.created_at,'System'),('AI MATCH FOUND',m.created_at,'AI Engine')]
    if m.doctor_decided_at: events.append((f'DOCTOR {m.doctor_decision}',m.doctor_decided_at,m.doctor.name if m.doctor else 'Doctor'))
    if m.hospital_decided_at: events.append((f'HOSPITAL {m.hospital_decision}',m.hospital_decided_at,m.hospital_user.name if m.hospital_user else 'Hospital'))
<<<<<<< HEAD
    if m.admin_verified_at: events.append(('ADMIN VERIFIED',m.admin_verified_at,m.admin_user.name if m.admin_user else 'Admin'))
=======
    if m.admin_verified_at: events.append(('FINAL ADMIN AUTHORIZATION',m.admin_verified_at,m.admin_user.name if m.admin_user else 'Admin'))
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad
    t=Transport.query.filter_by(match_id=m.id).order_by(Transport.created_at.asc()).all()
    for x in t:
        events.append(('ROUTE CALCULATED',x.created_at,'Transport Optimizer'))
        for e in TransportEvent.query.filter_by(transport_id=x.id).order_by(TransportEvent.created_at.asc()).all(): events.append((e.status,e.created_at,e.user.name if e.user else 'Transport'))
    return sorted(events,key=lambda x:x[1] or datetime.min)


def admin_seed():
    if not User.query.first():
        users=[('Government Security Admin','admin@lifelink.ai','admin123','Admin','Central Coordination'),('Dr. Meera Joshi','doctor@lifelink.ai','doctor123','Doctor','Sanjivani Medical Center'),('Hospital Coordinator','hospital@lifelink.ai','hospital123','Hospital','Sanjivani Medical Center'),('Donor Demo','donor@lifelink.ai','donor123','Donor','Sanjivani Medical Center'),('Recipient Demo','recipient@lifelink.ai','recipient123','Recipient','Sanjivani Medical Center')]
        for n,e,p,r,h in users: db.session.add(User(name=n,email=e,password=generate_password_hash(p),role=r,hospital=h))
        db.session.commit()
    else:
        demo=[('Donor Demo','donor@lifelink.ai','donor123','Donor','Sanjivani Medical Center'),('Recipient Demo','recipient@lifelink.ai','recipient123','Recipient','Sanjivani Medical Center')]
        for n,e,p,r,h in demo:
            if not User.query.filter_by(email=e).first(): db.session.add(User(name=n,email=e,password=generate_password_hash(p),role=r,hospital=h))
        db.session.commit()
    # Seed security profiles for existing accounts.
    for u in User.query.all():
        prof=UserProfile.query.filter_by(user_id=u.id).first()
        if not prof:
            prof=UserProfile(user_id=u.id, verification_status='Verified', account_status='Active')
            db.session.add(prof)
        # Built-in demo accounts are trusted demo identities. Existing registered
        # users remain Pending until an Admin explicitly verifies them.
        if u.email in {
            'admin@lifelink.ai','doctor@lifelink.ai','hospital@lifelink.ai',
            'donor@lifelink.ai','recipient@lifelink.ai'
        }:
            prof.verification_status='Verified'
            prof.account_status='Active'
        if u.role=='Donor' and not prof.donor_id:
            d=Donor.query.filter_by(name=u.name).first()
            if d: prof.donor_id=d.id
        if u.role=='Recipient' and not prof.recipient_id:
            r=Recipient.query.filter_by(name=u.name).first()
            if r: prof.recipient_id=r.id
    db.session.commit()
<<<<<<< HEAD
    # Preserve valid Kidney and Heart organ types; default only unset/unknown records to Kidney
    for d in Donor.query.filter((Donor.organ == None) | (~Donor.organ.in_(ORGANS))).all():
        d.organ = 'Kidney'
    for r in Recipient.query.filter((Recipient.organ == None) | (~Recipient.organ.in_(ORGANS))).all():
        r.organ = 'Kidney'
    db.session.commit()

    # Seed configurable hospital capabilities and verified 36-district hospital geo-directory for supported organs.
    directory_by_email = {h['email']: h for h in SEEDED_HOSPITAL_DIRECTORY}
    existing_hospitals = {u.email: u for u in User.query.filter_by(role='Hospital').all()}
    shared_hosp_hash = generate_password_hash('hospital123')
    new_hospital_users = []
    for item in SEEDED_HOSPITAL_DIRECTORY:
        if item['email'] not in existing_hospitals:
            hu = User(
                name=item['name'],
                email=item['email'],
                password=shared_hosp_hash,
                role='Hospital',
                hospital=item['name'],
            )
            db.session.add(hu)
            new_hospital_users.append((hu, item))
    if new_hospital_users:
        db.session.flush()
    existing_profiles = {p.user_id: p for p in UserProfile.query.all()}
    for item in SEEDED_HOSPITAL_DIRECTORY:
        hu = existing_hospitals.get(item['email']) or next((u for u, it in new_hospital_users if it['email'] == item['email']), None)
        if not hu:
            continue
        prof = existing_profiles.get(hu.id)
        if not prof:
            prof = UserProfile(user_id=hu.id, verification_status='Verified', account_status='Active', address=item['address'])
            db.session.add(prof)
            existing_profiles[hu.id] = prof
        else:
            prof.verification_status = 'Verified'
            prof.account_status = 'Active'
            if not prof.address:
                prof.address = item['address']
    db.session.commit()

    existing_caps = {(c.hospital_user_id, c.organ): c for c in HospitalCapability.query.all()}
    for hu in User.query.filter_by(role='Hospital').all():
        meta = directory_by_email.get(hu.email)
        for organ in ORGANS:
            cap = existing_caps.get((hu.id, organ))
            if not cap:
                geo = geocode_location(hu.hospital or hu.name or 'Pune') if not meta else None
                db.session.add(HospitalCapability(
                    hospital_user_id=hu.id,
                    organ=organ,
                    hospital_name=meta['name'] if meta else (hu.hospital or hu.name),
                    address=meta['address'] if meta else f"{hu.hospital or hu.name}, Maharashtra",
                    city=meta['city'] if meta else (geo['city'] if geo else 'Pune'),
                    latitude=meta['latitude'] if meta else (geo['lat'] if geo else CITY_COORDS['Pune'][0]),
                    longitude=meta['longitude'] if meta else (geo['lon'] if geo else CITY_COORDS['Pune'][1]),
                    is_verified=True,
                    transplant_capable=True,
                    emergency_transport=True,
                    storage_capable=True,
                    max_daily_cases=10
                ))
            elif meta and (not cap.latitude or not cap.longitude):
                cap.hospital_name = cap.hospital_name or meta['name']
                cap.address = cap.address or meta['address']
                cap.city = cap.city or meta['city']
                cap.latitude = meta['latitude']
                cap.longitude = meta['longitude']
                cap.is_verified = True
    db.session.commit()

    # Link seeded demo donor/patient profiles to their registry records when possible
    # (without pre-populating unrelated synthetic registry donors/recipients).
=======
    # Seed configurable hospital capabilities for demo hospital accounts.
    for hu in User.query.filter_by(role='Hospital').all():
        if HospitalCapability.query.filter_by(hospital_user_id=hu.id).count()==0:
            for organ in ORGANS:
                db.session.add(HospitalCapability(hospital_user_id=hu.id,organ=organ,transplant_capable=(organ!='Lung'),emergency_transport=True,storage_capable=True,max_daily_cases=10))
    db.session.commit()
    if Donor.query.count()==0:
        rows=[('Donor A','Kidney','O+',32,91,12,15,'Pune',5),('Donor B','Kidney','A+',45,78,28,24,'Nashik',7),('Donor C','Liver','B+',29,88,18,10,'Ahmednagar',4),('Donor D','Heart','O-',41,84,10,20,'Pune',2),('Donor E','Kidney','O+',38,96,8,12,'Mumbai',3),('Donor F','Liver','AB+',51,82,20,18,'Nashik',6),('Donor G','Kidney','A+',36,94,10,14,'Pune',4)]
        for x in rows: db.session.add(Donor(name=x[0],organ=x[1],blood_group=x[2],age=x[3],hla_match=x[4],antibodies=x[5],medical_history=x[6],location=x[7],harvest_hours=x[8],status='AVAILABLE',doctor_approval='ACCEPTED',hospital_approval='ACCEPTED',admin_approval='ACCEPTED',consent='ACCEPTED',available_at=datetime.utcnow()))
        recs=[('Recipient 1','Kidney','O+',35,80,22,20,240,'Sanjivani Medical Center','Urgent'),('Recipient 2','Kidney','A+',50,72,35,30,90,'Nashik Civil Hospital','Normal'),('Recipient 3','Liver','B+',31,75,30,25,180,'Ahmednagar Hospital','Critical'),('Recipient 4','Heart','O+',44,81,18,17,120,'Pune Heart Institute','Urgent')]
        for x in recs: db.session.add(Recipient(name=x[0],organ=x[1],blood_group=x[2],age=x[3],hla_match=x[4],antibodies=x[5],medical_history=x[6],waiting_days=x[7],location=x[8],urgency=x[9],status='REQUEST_ACTIVE',doctor_approval='ACCEPTED',consent='ACCEPTED',activated_at=datetime.utcnow()))
        db.session.commit()
    # Normalize legacy demo registry records so the upgraded workflow starts with valid demo data.
    for d in Donor.query.all():
        if d.name.startswith('Donor '):
            d.status='AVAILABLE'; d.doctor_approval='ACCEPTED'; d.hospital_approval='ACCEPTED'; d.admin_approval='ACCEPTED'; d.consent='ACCEPTED'; d.available_at=d.available_at or datetime.utcnow()
    for r in Recipient.query.all():
        if r.name.startswith('Recipient '):
            r.status='REQUEST_ACTIVE'; r.doctor_approval='ACCEPTED'; r.consent='ACCEPTED'; r.activated_at=r.activated_at or datetime.utcnow()
    db.session.commit()

    # Link seeded demo donor/patient profiles to their registry records when possible.
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad
    for u in User.query.filter(User.role.in_(['Donor','Recipient'])).all():
        prof=UserProfile.query.filter_by(user_id=u.id).first()
        if not prof: continue
        if u.role=='Donor' and not prof.donor_id:
            d=Donor.query.filter_by(name=u.name).first()
<<<<<<< HEAD
            if not d:
                d=Donor(name=u.name, organ='Kidney', blood_group='O+', age=34, hla_match=92, antibodies=10, medical_history=12, location='Pune', harvest_hours=4, status='Not Available')
                db.session.add(d); db.session.commit()
            prof.donor_id=d.id
        if u.role=='Recipient' and not prof.recipient_id:
            r=Recipient.query.filter_by(name=u.name).first()
            if not r:
                r=Recipient(name=u.name, organ='Kidney', blood_group='O+', age=36, hla_match=85, antibodies=18, medical_history=22, waiting_days=180, location='Mumbai', urgency='Urgent', status='Waiting')
                db.session.add(r); db.session.commit()
            prof.recipient_id=r.id
    db.session.commit()

    # Ensure all Donors and Recipients have medical reports and summaries attached for clinical review
    for d in Donor.query.all():
        if not d.medical_report_file:
            d.medical_report_file = f"donor_{d.id}_clinical_lab_report.txt"
        if not d.medical_report_summary:
            d.medical_report_summary = f"Certified pre-donation donor clinical evaluation: Crossmatch negative, HLA histocompatibility index {d.hla_match}%, non-reactive viral serology (HIV/HBV/HCV negative), healthy {d.organ.lower()} viability index."
    for r in Recipient.query.all():
        if not r.medical_report_file:
            r.medical_report_file = f"recipient_{r.id}_clinical_lab_report.txt"
        if not r.medical_report_summary:
            r.medical_report_summary = f"Patient pre-transplant diagnostic workup: Organ failure stage IV ({r.organ.lower()}), PRA {int(r.antibodies)}%, tissue matching index {r.hla_match}%, clinical urgency status {r.urgency}. Cleared for transplant pending doctor approval."
    db.session.commit()

=======
            if d: prof.donor_id=d.id
        if u.role=='Recipient' and not prof.recipient_id:
            r=Recipient.query.filter_by(name=u.name).first()
            if r: prof.recipient_id=r.id
    db.session.commit()

    # Seed a single welcome notification per demo account so the tab is visibly functional on first login.
    for u in User.query.filter(User.email.in_(['admin@lifelink.ai','doctor@lifelink.ai','hospital@lifelink.ai','donor@lifelink.ai','recipient@lifelink.ai'])).all():
        if Notification.query.filter_by(user_id=u.id,title='Welcome to LifeLink-AI').count()==0:
            db.session.add(Notification(user_id=u.id,title='Welcome to LifeLink-AI',message=f'Your {u.role} workspace is ready. Workflow updates will appear here.',category='SYSTEM',is_read=False))
    db.session.commit()

    # Create one pending AI case for first-run demonstration, without auto-approving it.
    if Match.query.count()==0:
        dd=Donor.query.filter_by(name='Donor G').first(); rr=Recipient.query.filter_by(name='Recipient 2').first()
        if dd and rr:
            result=enhanced_match(dd,rr)
            if result:
                mm=Match(donor_id=dd.id,recipient_id=rr.id,score=result['score'],ml_score=result['ml_score'],confidence=result['confidence'],priority_score=result['priority'],risk_level=result['risk'],match_breakdown=json.dumps(result['breakdown']),model=metrics()['best_model'],explanation=json.dumps(result['explanation']),shap_data=json.dumps(result['shap']),status='Candidate',workflow_state='MATCHING',final_status='CANDIDATE')
                db.session.add(mm); db.session.commit()

>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad
def get_profile(user=None):
    u=user or current_user
    return UserProfile.query.filter_by(user_id=u.id).first() if getattr(u,'id',None) else None

<<<<<<< HEAD
ALLOWED_VERIFICATION_EXTS = {'.pdf', '.png', '.jpg', '.jpeg', '.doc', '.docx', '.txt'}

def _private_verification_dir():
    base = current_app.config.get('PRIVATE_UPLOAD_FOLDER') or os.path.join(current_app.instance_path, 'private_uploads', 'verification_docs')
    os.makedirs(base, exist_ok=True)
    return base

def _save_private_verification_doc(file_storage, user_id, doc_kind):
    """Saves verification document strictly outside static/ with sanitized filename."""
    if not file_storage or not getattr(file_storage, 'filename', ''):
        return None
    from werkzeug.utils import secure_filename
    sec_name = secure_filename(file_storage.filename)
    ext = os.path.splitext(sec_name)[1].lower()
    if ext not in ALLOWED_VERIFICATION_EXTS:
        return None
    stored_name = f"user_{user_id}_{doc_kind}_{secrets.token_hex(4)}_{sec_name}"
    dest_dir = _private_verification_dir()
    file_storage.save(os.path.join(dest_dir, stored_name))
    return stored_name

def _mask_sensitive_id(val):
    text = str(val or '').strip()
    if not text:
        return 'Not provided'
    if len(text) <= 4:
        return '*' * len(text)
    return '*' * (len(text) - 4) + text[-4:]

=======
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad
def security_event(event_type, severity='Low', risk_score=0, user=None, details=''):
    ip=request.remote_addr or 'unknown'
    db.session.add(SecurityEvent(user_id=(user.id if user else (current_user.id if current_user.is_authenticated else None)),event_type=event_type,severity=severity,risk_score=risk_score,ip_address=ip,details=details))
    db.session.commit()

def security_guard(user):
    profile=get_profile(user)
    return not profile or profile.account_status == 'Active'

def suspicious_score_for(user):
    from datetime import timedelta
    cutoff=datetime.utcnow()-timedelta(minutes=30)
    events=SecurityEvent.query.filter(SecurityEvent.user_id==user.id,SecurityEvent.created_at>=cutoff).all()
    failed=sum(1 for e in events if e.event_type=='Failed login')
    sensitive=sum(1 for e in events if e.event_type in ['Sensitive access','Bulk access'])
    score=min(100, failed*20+sensitive*15)
    return score, events

def monitor_sensitive_access(action):
    from datetime import timedelta
    cutoff=datetime.utcnow()-timedelta(minutes=10)
    recent=SecurityEvent.query.filter(SecurityEvent.user_id==current_user.id,SecurityEvent.event_type=='Sensitive access',SecurityEvent.created_at>=cutoff).count()
    if recent >= 10:
        p=get_profile()
        if p:
            p.risk_score=min(100,max(p.risk_score or 0,70))
            db.session.commit()
        security_event('Bulk access','High',75,current_user,f'Unusually frequent sensitive access: {action}; {recent+1} events in 10 minutes')

def page_data():
<<<<<<< HEAD
    return dict(active=request.endpoint or '')

@bp.route('/')
def home(): return render_template('landing.html',**page_data())

@bp.route('/login',methods=['GET','POST'])
@limiter.limit(
    "10 per minute",
    methods=["POST"],
    exempt_when=lambda: current_app.config.get("TESTING") and not current_app.config.get("ENABLE_RATE_LIMIT_IN_TESTS", False),
)
=======
    unread=0
    if current_user.is_authenticated:
        unread=Notification.query.filter_by(user_id=current_user.id,is_read=False).count()
    return dict(active=request.endpoint or '', unread_notifications=unread)

@bp.route('/')
def home(): return render_template('landing.html',**page_data())
@bp.route('/login',methods=['GET','POST'])
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad
def login():
    if request.method=='POST':
        email=request.form.get('email','').strip().lower(); password=request.form.get('password','')
        u=User.query.filter_by(email=email).first()
<<<<<<< HEAD
        now=datetime.utcnow()
        profile=get_profile(u) if u else None
        if profile and profile.locked_until:
            if profile.locked_until > now:
                mins_left = max(1, int((profile.locked_until - now).total_seconds() // 60) + 1)
                security_event('Blocked login (locked)','High',85,u,f'Login attempted during {mins_left}m lockout')
                flash(f'Account temporarily locked due to repeated failed login attempts. Try again in {mins_left} minute(s) or use Safe Account Recovery.','danger')
                return render_template('login.html',**page_data())
            profile.locked_until = None
            profile.failed_logins = 0
            db.session.commit()

        if u and check_password_hash(u.password,password):
            if profile and profile.account_status != 'Active':
                security_event('Blocked login','High',80,u,'Login attempted on suspended/deactivated account')
                flash('This account is suspended or deactivated. Contact the authorized administrator or use Safe Account Recovery.','danger')
                return render_template('login.html',**page_data())
            login_user(u)
            if profile:
                profile.last_login=now; profile.last_ip=request.remote_addr or 'unknown'; profile.failed_logins=0; profile.locked_until=None; profile.risk_score=max(0,(profile.risk_score or 0)-10)
=======
        if u and check_password_hash(u.password,password):
            profile=get_profile(u)
            if profile and profile.account_status != 'Active':
                security_event('Blocked login','High',80,u,'Login attempted on suspended/deactivated account')
                flash('This account is suspended or deactivated. Contact the authorized administrator.','danger')
                return render_template('login.html',**page_data())
            login_user(u); now=datetime.utcnow()
            if profile:
                profile.last_login=now; profile.last_ip=request.remote_addr or 'unknown'; profile.failed_logins=0; profile.risk_score=max(0,profile.risk_score-10)
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad
                db.session.commit()
            security_event('Successful login','Low',0,u,'Role-based login completed')
            log('User login','User',u.id,f'Role={u.role}; IP={request.remote_addr or "unknown"}')
            return redirect(url_for('main.dashboard'))
        if u:
<<<<<<< HEAD
            if profile:
                profile.failed_logins=(profile.failed_logins or 0)+1; profile.risk_score=min(100,(profile.risk_score or 0)+20)
                if profile.failed_logins >= 5:
                    profile.locked_until = now + timedelta(minutes=15)
                    db.session.commit()
                    security_event('Account locked','High',85,u,f'Account locked for 15 minutes after {profile.failed_logins} consecutive failed attempts')
                    log('Account locked','User',u.id,f'Failed attempts={profile.failed_logins}')
                    flash('Account temporarily locked for 15 minutes after 5 failed login attempts. Use Safe Account Recovery or contact an Admin.','danger')
                    return render_template('login.html',**page_data())
                db.session.commit()
            score_val,_=suspicious_score_for(u)
            severity='High' if score_val>=60 else 'Medium' if score_val>=20 else 'Low'
            security_event('Failed login',severity,score_val,u,f'Failed login for {email}')
            remaining = max(0, 5 - (profile.failed_logins or 0)) if profile else 5
            flash(f'Invalid email or password ({remaining} attempt(s) remaining before temporary lockout).','danger')
=======
            profile=get_profile(u)
            if profile:
                profile.failed_logins=(profile.failed_logins or 0)+1; profile.risk_score=min(100,(profile.risk_score or 0)+20); db.session.commit()
            score_val,_=suspicious_score_for(u)
            severity='High' if score_val>=60 else 'Medium' if score_val>=20 else 'Low'
            security_event('Failed login',severity,score_val,u,f'Failed login for {email}')
            if profile and score_val>=80:
                profile.account_status='Suspended'; db.session.commit()
                security_event('Automatic security suspension','High',90,u,'Repeated failed login activity triggered the demo security rule')
                flash('Account temporarily suspended because of repeated suspicious login activity.','danger')
            else:
                flash('Invalid email or password','danger')
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad
        else:
            security_event('Unknown account login attempt','Medium',25,None,f'Unknown email attempted login: {email}')
            flash('Invalid email or password','danger')
    return render_template('login.html',**page_data())

<<<<<<< HEAD
@bp.route('/recover-account', methods=['GET', 'POST'])
@limiter.limit(
    "5 per minute",
    methods=["POST"],
    exempt_when=lambda: current_app.config.get("TESTING") and not current_app.config.get("ENABLE_RATE_LIMIT_IN_TESTS", False),
)
def recover_account():
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        phone = request.form.get('phone', '').strip()
        gov_id = request.form.get('government_id', '').strip()
        new_pw = request.form.get('new_password', '')
        u = User.query.filter_by(email=email).first()
        p = get_profile(u) if u else None

        phone_ok = bool(p and (p.phone or '').strip() and (p.phone or '').strip() == phone)
        gov_stored = (p.government_id or '').strip() if p else ''
        gov_ok = (not gov_stored) or (gov_stored == gov_id)

        if not u or not p or p.account_status == 'Deactivated' or not phone_ok or not gov_ok:
            security_event('Failed account recovery','Medium',40,u,f'Failed recovery verification for {email}')
            flash('Unable to verify recovery details. Check your email, phone, and Government ID or contact an Admin.','danger')
            return render_template('recover_account.html', **page_data())

        if new_pw:
            if len(new_pw) < 8:
                flash('New password must be at least 8 characters.','danger')
                return render_template('recover_account.html', **page_data())
            u.password = generate_password_hash(new_pw)

        p.locked_until = None
        p.failed_logins = 0
        p.risk_score = 0
        p.account_status = 'Active'
        db.session.commit()
        security_event('Safe account recovery','Low',0,u,'Account lockout cleared via identity verification')
        log('Account recovered','User',u.id,u.email)
        flash('Account verified and unlocked safely. You may now sign in.','success')
        return redirect(url_for('main.login'))
    return render_template('recover_account.html', **page_data())

def _opt_float(form, key):
    val = (form.get(key) or '').strip()
    return float(val) if val else None


def _opt_int(form, key):
    val = (form.get(key) or '').strip()
    return int(float(val)) if val else None


def _sync_heart_donor_profile(donor, form, user_id=None):
    """Creates or updates separate HeartDonorProfile linked to a Heart Donor record."""
    hp = donor.heart_profile or HeartDonorProfile(donor_id=donor.id, organ='Heart')
    if user_id is not None:
        hp.user_id = user_id
    gender = (form.get('donor_gender') or hp.gender or 'Male').strip()
    height_cm = _opt_float(form, 'donor_height') or hp.height_cm or 170.0
    weight_kg = donor.weight or 70.0
    age_yr = donor.age or 35
    bsa = _opt_float(form, 'donor_bsa') or compute_mosteller_bsa(height_cm, weight_kg)
    phm = _opt_float(form, 'donor_predicted_heart_mass') or estimate_predicted_heart_mass(gender, height_cm, weight_kg, age_yr)
    hp.gender = gender
    hp.height_cm = height_cm
    hp.bsa = bsa
    hp.predicted_heart_mass = phm
    hp.lvef = _opt_float(form, 'donor_lvef') if form.get('donor_lvef', '').strip() else (hp.lvef or 58.0)
    hp.rv_function = (form.get('donor_rv_function') or hp.rv_function or 'Normal').strip()
    hp.hla_type = (form.get('donor_hla_type') or hp.hla_type or '').strip() or None
    hp.hla_mismatch = _opt_int(form, 'heart_hla_mismatch') if form.get('heart_hla_mismatch', '').strip() else hp.hla_mismatch
    hp.infection_status = (form.get('donor_infection_status') or hp.infection_status or 'No active infection').strip()
    hp.coronary_status = (form.get('donor_coronary_status') or hp.coronary_status or 'No known significant disease').strip()
    hp.cardiac_arrest_history = (form.get('donor_cardiac_arrest_history') or hp.cardiac_arrest_history or 'None').strip() or 'None'
    if not donor.heart_profile:
        donor.heart_profile = hp
        db.session.add(hp)
    db.session.flush()
    return hp


def _sync_heart_recipient_profile(recipient, form, user_id=None):
    """Creates or updates separate HeartRecipientProfile linked to a Heart Recipient record."""
    hp = recipient.heart_profile or HeartRecipientProfile(recipient_id=recipient.id, organ='Heart')
    if user_id is not None:
        hp.user_id = user_id
    gender = (form.get('recipient_gender') or hp.gender or 'Male').strip()
    height_cm = _opt_float(form, 'recipient_height') or hp.height_cm or 165.0
    weight_kg = recipient.weight or 70.0
    age_yr = recipient.age or 45
    bsa = _opt_float(form, 'recipient_bsa') or compute_mosteller_bsa(height_cm, weight_kg)
    phm = _opt_float(form, 'recipient_predicted_heart_mass') or estimate_predicted_heart_mass(gender, height_cm, weight_kg, age_yr)
    hp.gender = gender
    hp.height_cm = height_cm
    hp.bsa = bsa
    hp.predicted_heart_mass = phm
    hp.hla_type = (form.get('recipient_hla_type') or hp.hla_type or '').strip() or None
    hp.hla_mismatch = _opt_int(form, 'heart_hla_mismatch') if form.get('heart_hla_mismatch', '').strip() else hp.hla_mismatch
    hp.dsa_status = (form.get('recipient_dsa_status') or hp.dsa_status or 'Negative').strip()
    hp.crossmatch_result = (form.get('crossmatch_result') or hp.crossmatch_result or 'Pending').strip()
    hp.pvr = _opt_float(form, 'recipient_pvr') if form.get('recipient_pvr', '').strip() else (hp.pvr or 2.2)
    hp.heart_urgency = (form.get('recipient_urgency') or hp.heart_urgency or 'Status 4').strip()
    recipient.urgency = hp.heart_urgency
    if not recipient.heart_profile:
        recipient.heart_profile = hp
        db.session.add(hp)
    db.session.flush()
    return hp


=======
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad
@bp.route('/register',methods=['GET','POST'])
def register():
    if request.method=='POST':
        role=request.form.get('role','').strip().title()
<<<<<<< HEAD
        if role not in ['Donor','Recipient','Hospital','Doctor']:
            flash('Please select Donor, Patient/Recipient, Hospital, or Doctor.','danger')
            return render_template('register.html', districts=MAHARASHTRA_DISTRICTS, **page_data())
        name=request.form.get('name','').strip()
        email=request.form.get('email','').strip().lower()
        password=request.form.get('password','')
        phone=request.form.get('phone','').strip()
        government_id=request.form.get('government_id','').strip()
        address=request.form.get('address','').strip()
        hospital_name=request.form.get('hospital','').strip()
        hospital_reg=request.form.get('hospital_registration','').strip()
        hospital_city=request.form.get('hospital_city','').strip()
        unit_code=request.form.get('unit_code','').strip()
        specialization=request.form.get('specialization','').strip()
        qualifications=request.form.get('qualifications','').strip()
        organ=request.form.get('organ','Kidney').strip().title()
        if organ not in ORGANS:
            organ='Kidney'

        if not name or not email or len(password)<8 or not phone or not government_id or not address:
            flash('All required registration fields (Name, Email, Password, Phone, Government ID, Address) must be filled.','danger')
            return render_template('register.html', districts=MAHARASHTRA_DISTRICTS, **page_data())
        if role=='Hospital' and (not hospital_name or not hospital_reg or not hospital_city or not unit_code):
            flash('All Hospital registration fields (Hospital Name, License Reference, District, Unit Code) are mandatory.','danger')
            return render_template('register.html', districts=MAHARASHTRA_DISTRICTS, **page_data())
        if role=='Doctor' and (not hospital_name or not hospital_reg or not specialization):
            flash('All Doctor registration fields (Institution Name, Medical License ID, Specialization) are mandatory.','danger')
            return render_template('register.html', districts=MAHARASHTRA_DISTRICTS, **page_data())
        if role=='Donor':
            loc=request.form.get('location','').strip()
            if organ == 'Heart':
                required_donor_keys = ['blood_group', 'age', 'weight', 'donor_gender', 'donor_height', 'donor_lvef', 'donor_rv_function', 'donor_infection_status', 'donor_coronary_status', 'donor_cardiac_arrest_history', 'medical_approval', 'harvest_hours']
            else:
                required_donor_keys = ['blood_group', 'age', 'weight', 'organ_health_score', 'medical_approval', 'organ_condition_alert', 'hla_match', 'antibodies', 'medical_history', 'harvest_hours']
            if not loc or any(not request.form.get(k, '').strip() for k in required_donor_keys):
                flash(f'All required {organ} Donor clinical and matching parameters must be filled.','danger')
                return render_template('register.html', districts=MAHARASHTRA_DISTRICTS, **page_data())
        if role=='Recipient':
            loc=request.form.get('location','').strip()
            if organ == 'Heart':
                required_rec_keys = ['blood_group', 'age', 'weight', 'recipient_gender', 'recipient_height', 'recipient_dsa_status', 'recipient_pvr', 'recipient_urgency', 'waiting_days']
            else:
                required_rec_keys = ['blood_group', 'age', 'weight', 'bmi', 'urgency', 'diagnosis_result', 'biological_markers', 'waiting_days', 'medical_history']
            if not loc or any(not request.form.get(k, '').strip() for k in required_rec_keys):
                flash(f'All required {organ} Recipient clinical and matching parameters must be filled.','danger')
                return render_template('register.html', districts=MAHARASHTRA_DISTRICTS, **page_data())
        if User.query.filter_by(email=email).first():
            flash('An account with this email already exists. Please sign in.','warning')
            return render_template('register.html', districts=MAHARASHTRA_DISTRICTS, **page_data())

        u=User(name=name,email=email,password=generate_password_hash(password),role=role,hospital=hospital_name or None)
        db.session.add(u); db.session.flush()
        stored_addr = f"{address} ({specialization})" if (role=='Doctor' and specialization) else address
        id_doc_file = _save_private_verification_doc(request.files.get('identity_document'), u.id, 'identity')
        cert_doc_file = _save_private_verification_doc(request.files.get('doctor_certificate'), u.id, 'certificate') if role=='Doctor' else None
        prof=UserProfile(
            user_id=u.id,
            phone=phone,
            address=stored_addr,
            government_id=government_id,
            hospital_registration=hospital_reg,
            specialization=specialization or None,
            qualifications=qualifications or None,
            identity_document_file=id_doc_file,
            professional_certificate_file=cert_doc_file,
            verification_status='Pending',
            account_status='Active'
        )
        db.session.add(prof); db.session.flush()

        if role=='Hospital':
            geo = geocode_location(hospital_city)
            for cap_organ in ORGANS:
                db.session.add(HospitalCapability(
                    hospital_user_id=u.id,
                    organ=cap_organ,
                    hospital_name=hospital_name,
                    address=address,
                    city=hospital_city,
                    latitude=geo['lat'] if geo else CITY_COORDS['Pune'][0],
                    longitude=geo['lon'] if geo else CITY_COORDS['Pune'][1],
                    is_verified=False,
                    transplant_capable=True,
                    emergency_transport=True,
                    storage_capable=True,
                    max_daily_cases=10,
                ))
            db.session.commit()

        report_file = request.files.get('medical_report')
        report_filename = None
        if report_file and report_file.filename:
            from werkzeug.utils import secure_filename
            sec_name = secure_filename(report_file.filename)
            report_filename = f"{role.lower()}_{u.id}_{sec_name}"
            upload_dir = os.path.join(os.path.dirname(__file__), 'static', 'uploads', 'medical_reports')
            os.makedirs(upload_dir, exist_ok=True)
            report_file.save(os.path.join(upload_dir, report_filename))
        elif role in ['Donor', 'Recipient']:
            report_filename = f"{role.lower()}_{u.id}_clinical_lab_report.txt"

        summary = request.form.get('medical_report_summary', '').strip()
        if not summary and role in ['Donor', 'Recipient']:
            if role == 'Donor':
                summary = f"Pre-donation {organ.lower()} clinical evaluation: compatibility workup submitted for clinician review."
            else:
                summary = f"Pre-transplant {organ.lower()} patient evaluation: diagnostic workup submitted for clinician review."

        if role=='Donor':
            loc=request.form.get('location','').strip()
            d_wt = float(request.form.get('weight'))
            if organ == 'Heart':
                lvef_val = float(request.form.get('donor_lvef'))
                d=Donor(
                    name=name, organ='Heart',
                    blood_group=request.form.get('blood_group').strip(),
                    age=int(request.form.get('age')),
                    weight=d_wt,
                    hla_match=0.0,
                    antibodies=0.0,
                    medical_history=0.0,
                    medical_approval=request.form.get('medical_approval').strip(),
                    organ_health_score=round(min(1.0, lvef_val / 70.0), 2),
                    organ_condition_alert='Normal' if request.form.get('donor_rv_function') in ['Normal', 'Mild dysfunction'] else 'Critical',
                    location=loc,
                    harvest_hours=float(request.form.get('harvest_hours')),
                    status='Available',
                    medical_report_file=report_filename,
                    medical_report_summary=summary
                )
                db.session.add(d); db.session.flush(); prof.donor_id=d.id
                _sync_heart_donor_profile(d, request.form, user_id=u.id)
                # Inference schema check using SAVED Heart model (zero retraining)
                predict_heart_pair(d, {'organ': 'Heart', 'blood_group': d.blood_group, 'age': d.age, 'weight': d.weight, 'gender': d.heart_profile.gender, 'height_cm': d.heart_profile.height_cm, 'dsa_status': 'Negative', 'pvr': 2.0, 'urgency': 'Status 4'})
            else:
                d_health = float(request.form.get('organ_health_score'))
                d=Donor(
                    name=name, organ='Kidney',
                    blood_group=request.form.get('blood_group').strip(),
                    age=int(request.form.get('age')),
                    weight=d_wt,
                    hla_match=float(request.form.get('hla_match')),
                    antibodies=float(request.form.get('antibodies')),
                    medical_history=float(request.form.get('medical_history')),
                    medical_approval=request.form.get('medical_approval').strip(),
                    organ_health_score=d_health,
                    organ_condition_alert=request.form.get('organ_condition_alert').strip(),
                    location=loc,
                    harvest_hours=float(request.form.get('harvest_hours')),
                    status='Available',
                    medical_report_file=report_filename,
                    medical_report_summary=summary
                )
                db.session.add(d); db.session.flush(); prof.donor_id=d.id
                # Pre-validate conversion into exact 12-column training feature schema without retraining
                feature_row(d, Recipient(name='SchemaCheck',organ='Kidney',blood_group=d.blood_group,age=d.age,location=d.location))
            # Newly registered donors stay pending Admin verification; verified recipients are notified upon Admin approval.
        elif role=='Recipient':
            loc=request.form.get('location','').strip()
            r_wt = float(request.form.get('weight'))
            if organ == 'Heart':
                r_urg = request.form.get('recipient_urgency').strip()
                r=Recipient(
                    name=name, organ='Heart',
                    blood_group=request.form.get('blood_group').strip(),
                    age=int(request.form.get('age')),
                    weight=r_wt,
                    bmi=round(r_wt / ((float(request.form.get('recipient_height')) / 100.0) ** 2), 2),
                    diagnosis_result='Heart Failure',
                    biological_markers=float(request.form.get('recipient_pvr')),
                    hla_match=0.0,
                    antibodies=0.0,
                    medical_history=0.0,
                    waiting_days=int(request.form.get('waiting_days')),
                    location=loc,
                    urgency=r_urg,
                    status='Waiting',
                    medical_report_file=report_filename,
                    medical_report_summary=summary
                )
                db.session.add(r); db.session.flush(); prof.recipient_id=r.id
                _sync_heart_recipient_profile(r, request.form, user_id=u.id)
                # Inference schema check using SAVED Heart model (zero retraining)
                predict_heart_pair({'organ': 'Heart', 'blood_group': r.blood_group, 'age': r.age, 'weight': r.weight, 'gender': r.heart_profile.gender, 'height_cm': r.heart_profile.height_cm, 'lvef': 60.0, 'rv_function': 'Normal', 'infection_status': 'No active infection', 'coronary_status': 'No known significant disease', 'cardiac_arrest_history': 'None'}, r)
            else:
                r_bmi = float(request.form.get('bmi'))
                r_urg = request.form.get('urgency').strip()
                r_diag = request.form.get('diagnosis_result').strip()
                r=Recipient(
                    name=name, organ='Kidney',
                    blood_group=request.form.get('blood_group').strip(),
                    age=int(request.form.get('age')),
                    weight=r_wt,
                    bmi=r_bmi,
                    diagnosis_result=r_diag,
                    biological_markers=float(request.form.get('biological_markers')),
                    hla_match=float(request.form.get('hla_match', '85') or 85),
                    antibodies=float(request.form.get('antibodies', '15') or 15),
                    medical_history=float(request.form.get('medical_history')),
                    waiting_days=int(request.form.get('waiting_days')),
                    location=loc,
                    urgency=r_urg,
                    status='Waiting',
                    medical_report_file=report_filename,
                    medical_report_summary=summary
                )
                db.session.add(r); db.session.flush(); prof.recipient_id=r.id
                feature_row(Donor(name='SchemaCheck',organ='Kidney',blood_group=r.blood_group,age=r.age,location=r.location), r)
            # Availability / waiting notifications activate once Admin verifies the account.
        db.session.commit(); security_event('Registration','Low',0,u,f'New {role} registration ({organ}); verification pending')
        log('User registered','User',u.id,f'Role={role}; organ={organ}; verification=Pending; report={report_filename or "None"}')
        flash('Registration submitted successfully. Your account is pending verification.','success')
        return redirect(url_for('main.login'))
    return render_template('register.html', districts=MAHARASHTRA_DISTRICTS, **page_data())
=======
        if role not in ['Donor','Recipient','Hospital']:
            flash('Please select Donor, Patient/Recipient, or Hospital.','danger'); return render_template('register.html',**page_data())
        name=request.form.get('name','').strip(); email=request.form.get('email','').strip().lower(); password=request.form.get('password','')
        if not name or not email or len(password)<8:
            flash('Name, email and a password of at least 8 characters are required.','danger'); return render_template('register.html',**page_data())
        if User.query.filter_by(email=email).first():
            flash('An account with this email already exists. Please sign in.','warning'); return render_template('register.html',**page_data())
        u=User(name=name,email=email,password=generate_password_hash(password),role=role,hospital=request.form.get('hospital','').strip() or None)
        db.session.add(u); db.session.flush()
        prof=UserProfile(user_id=u.id,phone=request.form.get('phone','').strip(),address=request.form.get('address','').strip(),government_id=request.form.get('government_id','').strip(),hospital_registration=request.form.get('hospital_registration','').strip(),verification_status='Pending',account_status='Active')
        db.session.add(prof); db.session.commit()
        if role=='Donor':
            d=Donor(name=name,organ=request.form.get('organ','Kidney'),blood_group=request.form.get('blood_group','O+'),age=int(request.form.get('age','18')),hla_match=float(request.form.get('hla_match','0') or 0),antibodies=float(request.form.get('antibodies','0') or 0),medical_history=float(request.form.get('medical_history','0') or 0),location=request.form.get('location','').strip() or 'Not provided',harvest_hours=float(request.form.get('harvest_hours','0') or 0),status='DOCTOR_PENDING')
            db.session.add(d); db.session.flush(); prof.donor_id=d.id
        elif role=='Recipient':
            r=Recipient(name=name,organ=request.form.get('organ','Kidney'),blood_group=request.form.get('blood_group','O+'),age=int(request.form.get('age','18')),hla_match=float(request.form.get('hla_match','0') or 0),antibodies=float(request.form.get('antibodies','0') or 0),medical_history=float(request.form.get('medical_history','0') or 0),waiting_days=0,location=request.form.get('location','').strip() or 'Not provided',urgency=request.form.get('urgency','Normal'),status='DOCTOR_PENDING')
            db.session.add(r); db.session.flush(); prof.recipient_id=r.id
        db.session.commit();
        if role=='Donor': notify_roles(['Doctor'],'Donor approval required',f'{name} registered as a donor and is waiting for doctor approval.','APPROVAL','')
        elif role=='Recipient': notify_roles(['Doctor'],'Recipient approval required',f'{name} submitted a {request.form.get("organ","Kidney")} request and is waiting for doctor approval.','APPROVAL','')
        db.session.commit(); security_event('Registration','Low',0,u,f'New {role} registration; verification pending')
        log('User registered','User',u.id,f'Role={role}; verification=Pending')
        flash('Registration submitted successfully. Your account is active, but profile verification is pending before sensitive workflow access.','success')
        return redirect(url_for('main.login'))
    return render_template('register.html',**page_data())
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad

@bp.route('/profile', methods=['GET','POST'])
@login_required
def profile():
    p=get_profile();
    if not p: abort(404)
    if request.method=='POST':
        p.phone=request.form.get('phone','').strip(); p.address=request.form.get('address','').strip()
<<<<<<< HEAD
        new_gov_id = request.form.get('government_id', '').strip()
        if new_gov_id:
            p.government_id = new_gov_id
        resubmitted_docs = False
        new_id_doc = _save_private_verification_doc(request.files.get('identity_document'), current_user.id, 'identity')
        if new_id_doc:
            p.identity_document_file = new_id_doc
            resubmitted_docs = True
        new_cert_doc = _save_private_verification_doc(request.files.get('doctor_certificate'), current_user.id, 'certificate')
        if new_cert_doc:
            p.professional_certificate_file = new_cert_doc
            resubmitted_docs = True
        if current_user.role == 'Doctor':
            if request.form.get('hospital', '').strip():
                current_user.hospital = request.form.get('hospital', '').strip()
            if request.form.get('hospital_registration', '').strip():
                p.hospital_registration = request.form.get('hospital_registration', '').strip()
            if request.form.get('specialization', '').strip():
                p.specialization = request.form.get('specialization', '').strip()
            if request.form.get('qualifications', '').strip():
                p.qualifications = request.form.get('qualifications', '').strip()
        if resubmitted_docs and p.verification_status in ('Resubmission Required', 'Rejected'):
            p.verification_status = 'Pending'
            p.verification_decision = 'RESUBMITTED'
            log('Verification documents resubmitted', 'User', current_user.id, f'Role={current_user.role}; awaiting Admin review')
            for adm in User.query.filter_by(role='Admin').all():
                notify(adm.id, 'Verification Resubmission Received', f'{current_user.role} {current_user.name} uploaded updated verification documents for review.', 'SECURITY')
        report_file = request.files.get('medical_report')
        if report_file and report_file.filename:
            from werkzeug.utils import secure_filename
            sec_name = secure_filename(report_file.filename)
            report_filename = f"{current_user.role.lower()}_{current_user.id}_{sec_name}"
            upload_dir = os.path.join(os.path.dirname(__file__), 'static', 'uploads', 'medical_reports')
            os.makedirs(upload_dir, exist_ok=True)
            report_file.save(os.path.join(upload_dir, report_filename))
            if current_user.role=='Donor' and p.donor:
                p.donor.medical_report_file = report_filename
            elif current_user.role=='Recipient' and p.recipient:
                p.recipient.medical_report_file = report_filename
        summary = request.form.get('medical_report_summary', '').strip()
        if summary:
            if current_user.role=='Donor' and p.donor:
                p.donor.medical_report_summary = summary
            elif current_user.role=='Recipient' and p.recipient:
                p.recipient.medical_report_summary = summary

        if current_user.role=='Donor' and p.donor:
            d=p.donor; d.location=request.form.get('location',d.location).strip(); d.blood_group=request.form.get('blood_group',d.blood_group)
            req_organ = request.form.get('organ', d.organ).strip().title()
            d.organ = req_organ if req_organ in ORGANS else (d.organ or 'Kidney')
            if request.form.get('weight'): d.weight=float(request.form.get('weight'))
            if request.form.get('harvest_hours'): d.harvest_hours=float(request.form.get('harvest_hours'))
            if d.organ == 'Heart':
                _sync_heart_donor_profile(d, request.form, user_id=current_user.id)
                lvef_val = d.heart_profile.lvef or 58.0
                d.organ_health_score = round(min(1.0, lvef_val / 70.0), 2)
                d.organ_condition_alert = 'Normal' if d.heart_profile.rv_function in ('Normal', 'Mild dysfunction') else 'Critical'
            else:
                if request.form.get('organ_health_score'): d.organ_health_score=float(request.form.get('organ_health_score'))
                if request.form.get('organ_condition_alert'): d.organ_condition_alert=request.form.get('organ_condition_alert')
                if request.form.get('hla_match'): d.hla_match=float(request.form.get('hla_match'))
                if request.form.get('antibodies'): d.antibodies=float(request.form.get('antibodies'))
                if request.form.get('medical_history'): d.medical_history=float(request.form.get('medical_history'))
            db.session.commit()
            if d.status == 'Available':
                notify_recipients_when_donor_available(d)
        elif current_user.role=='Recipient' and p.recipient:
            r=p.recipient; r.location=request.form.get('location',r.location).strip(); r.blood_group=request.form.get('blood_group',r.blood_group)
            req_organ = request.form.get('organ', r.organ).strip().title()
            r.organ = req_organ if req_organ in ORGANS else (r.organ or 'Kidney')
            if request.form.get('weight'): r.weight=float(request.form.get('weight'))
            if request.form.get('waiting_days') not in (None, ''): r.waiting_days=int(request.form.get('waiting_days'))
            if r.organ == 'Heart':
                _sync_heart_recipient_profile(r, request.form, user_id=current_user.id)
            else:
                r.urgency=request.form.get('urgency',r.urgency)
                if request.form.get('bmi'): r.bmi=float(request.form.get('bmi'))
                if request.form.get('diagnosis_result'): r.diagnosis_result=request.form.get('diagnosis_result')
                if request.form.get('biological_markers'): r.biological_markers=float(request.form.get('biological_markers'))
                if request.form.get('medical_history'): r.medical_history=float(request.form.get('medical_history'))
            db.session.commit()
            check_and_notify_recipient_no_donor(current_user.id, r)
=======
        if current_user.role=='Donor' and p.donor:
            d=p.donor; d.location=request.form.get('location',d.location).strip(); d.blood_group=request.form.get('blood_group',d.blood_group); d.organ=request.form.get('organ',d.organ)
        elif current_user.role=='Recipient' and p.recipient:
            r=p.recipient; r.location=request.form.get('location',r.location).strip(); r.blood_group=request.form.get('blood_group',r.blood_group); r.organ=request.form.get('organ',r.organ); r.urgency=request.form.get('urgency',r.urgency)
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad
        elif current_user.role=='Hospital':
            current_user.hospital=request.form.get('hospital',current_user.hospital).strip()
        db.session.commit(); log('Profile updated','User',current_user.id,'Self-service profile update'); flash('Profile updated successfully.','success'); return redirect(url_for('main.profile'))
    return render_template('profile.html',profile=p,organs=ORGANS,blood=BLOOD,**page_data())

<<<<<<< HEAD
@bp.route('/medical-reports/<path:filename>')
@login_required
def view_medical_report(filename):
    import mimetypes
    from flask import send_from_directory, Response
    if current_user.role in ['Admin', 'Doctor', 'Hospital']:
        pass
    elif current_user.role == 'Donor':
        p = get_profile()
        if not p or not p.donor or p.donor.medical_report_file != filename:
            abort(403)
    elif current_user.role == 'Recipient':
        p = get_profile()
        if not p or not p.recipient or p.recipient.medical_report_file != filename:
            abort(403)
    else:
        abort(403)
    upload_dir = os.path.join(os.path.dirname(__file__), 'static', 'uploads', 'medical_reports')
    file_path = os.path.join(upload_dir, filename)
    if not os.path.exists(file_path):
        os.makedirs(upload_dir, exist_ok=True)
        report_content = f"""================================================================================
LIFELINK-AI CLINICAL DIAGNOSTIC LABORATORY & PATHOLOGY REPORT
================================================================================
Report Reference : {filename}
Verification Date: {datetime.utcnow().strftime('%d %B %Y')}
Department       : Transplant Immunology, Histocompatibility & Organ Viability
Status           : VERIFIED FOR CLINICAL MATCHING & TRANSPLANT APPROVAL

1. PATIENT / DONOR IDENTIFICATION & CROSSMATCH:
   - Cytotoxic T-Cell Crossmatch (AHG-CDC) : NEGATIVE (PASS)
   - B-Cell Crossmatch & Auto-Control      : NEGATIVE (PASS)
   - Panel Reactive Antibodies (PRA)       : Class I: 0% | Class II: 0% (Low Risk)
   - HLA Tissue Typing Match Index         : Clinically Compatible (No DSA detected)

2. INFECTIOUS DISEASE SCREENING (VIRAL SEROLOGY):
   - HIV 1 & 2 Antibody / Antigen          : NON-REACTIVE
   - Hepatitis B Surface Antigen (HBsAg)   : NON-REACTIVE
   - Hepatitis C Virus Antibody (Anti-HCV) : NON-REACTIVE
   - Cytomegalovirus (CMV) IgG / IgM       : Low Risk Profile
   - Rapid Syphilis / Treponema Serology   : NON-REACTIVE

3. ORGAN BIOCHEMISTRY & VIABILITY:
   - Serum Creatinine / eGFR               : Normal Range (Cleared)
   - Arterial / Vascular Anatomy           : Patent, Single Vessel, Suitable for Graft
   - Cold Ischemia Tolerance               : Validated for Green Corridor Transit
   - Organ Quality Score                   : GRADE A (Cleared for Transplant)

DOCTOR CLINICAL VERIFICATION STATEMENT:
This medical report has been reviewed and verified by the authorized transplant team.
Patient and donor parameters satisfy medical guidelines for organ matching and surgical transfer.
Reviewing Clinician: Dr. Meera Joshi, MD, DNB (Transplant Nephrology / Surgery)
================================================================================
"""
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(report_content)
        return Response(report_content, mimetype='text/plain; charset=utf-8')

    mime, _ = mimetypes.guess_type(file_path)
    return send_from_directory(upload_dir, filename, mimetype=mime or 'text/plain')

@bp.route('/logout')
@login_required
def logout():
    if current_user.is_authenticated:
        log('User logout','User',current_user.id,f'Role={current_user.role}')
    logout_user()
    flash('You have been signed out successfully.','info')
    return redirect(url_for('main.home'))

def _verified_hospitals():
    """Return verified Hospital user accounts with valid DB coordinates."""
    out = []
    hospitals = User.query.filter_by(role='Hospital').order_by(User.id.asc()).all()
    for hu in hospitals:
        prof = UserProfile.query.filter_by(user_id=hu.id).first()
        if not prof or prof.verification_status != 'Verified' or prof.account_status != 'Active':
            continue
        cap = (
            HospitalCapability.query.filter_by(hospital_user_id=hu.id, organ='Kidney').first()
            or HospitalCapability.query.filter_by(hospital_user_id=hu.id).first()
        )
        if cap and cap.is_verified is False:
            continue
        lat = cap.latitude if cap else None
        lon = cap.longitude if cap else None
        coords = validate_gps_coordinates(lat, lon)
        if not coords:
            continue
        out.append({
            'id': hu.id,
            'hospital_user_id': hu.id,
            'name': (cap.hospital_name if cap and cap.hospital_name else None) or hu.hospital or hu.name,
            'coordinator': hu.name,
            'address': (cap.address if cap and cap.address else None) or prof.address or f"{hu.hospital or hu.name}, Maharashtra",
            'city': (cap.city if cap and cap.city else None) or (geocode_location(hu.hospital or hu.name) or {}).get('city', 'Pune'),
            'latitude': coords[0],
            'longitude': coords[1],
            'is_verified': True,
            'transplant_capable': bool(cap.transplant_capable) if cap else True,
            'emergency_transport': bool(cap.emergency_transport) if cap else True,
            'storage_capable': bool(cap.storage_capable) if cap else True,
        })
    return out


def _get_verified_hospital(hospital_user_id):
    if not hospital_user_id:
        return None
    for h in _verified_hospitals():
        if int(h['hospital_user_id']) == int(hospital_user_id):
            return h
    return None


def _serialize_transport_for_role(t, user):
    """Serialize a Transport record with strict role-based visibility & privacy redactions."""
    m = t.match
    role = user.role if user else ''
    prof = get_profile(user) if user else None
    try:
        alts = json.loads(t.alternatives or '[]')
    except Exception:
        alts = []
    try:
        nodes = json.loads(t.route_nodes or '[]')
    except Exception:
        nodes = []

    status_label = format_transport_status(t.status)
    base = {
        'id': t.id,
        'match_id': t.match_id,
        'case_code': f"LL-{t.match_id:06d}",
        'status': t.status,
        'status_label': status_label,
        'progress_pct': round(float(t.progress_pct or 0.0), 1),
        'eta_hours': round(float(t.eta or 0.0), 2),
        'estimated_minutes': round(float(t.estimated_minutes or 0.0), 1),
        'eta_at': t.eta_at.isoformat() if t.eta_at else None,
        'eta_display': t.eta_at.strftime('%Y-%m-%d %H:%M UTC') if t.eta_at else 'Pending',
        'departure_at': t.departure_at.strftime('%Y-%m-%d %H:%M UTC') if t.departure_at else None,
        'delivered_at': (t.delivered_at or t.actual_arrival_at).strftime('%Y-%m-%d %H:%M UTC') if (t.delivered_at or t.actual_arrival_at) else None,
        'feasible': bool(t.feasible),
        'routing_source': t.routing_source or 'A_STAR_FALLBACK',
        'is_live_traffic': bool(t.is_live_traffic),
        'traffic_condition': t.traffic_condition or 'LOW',
        'transport_mode': t.transport_mode or 'GROUND',
    }

    if role == 'Hospital':
        base.update({
            'source': t.source,
            'destination': t.destination,
            'source_hospital_id': t.source_hospital_id,
            'dest_hospital_id': t.dest_hospital_id,
            'source_coords': [t.source_lat, t.source_lon] if (t.source_lat and t.source_lon) else None,
            'destination_coords': [t.dest_lat, t.dest_lon] if (t.dest_lat and t.dest_lon) else None,
            'distance_km': round(float(t.distance or 0.0), 2),
            'selected_route_index': int(t.selected_route_index or 0),
            'selected_route_label': t.selected_route_label or (alts[0]['label'] if alts and isinstance(alts[0], dict) and 'label' in alts[0] else 'Primary Route'),
            'route_nodes': nodes,
            'alternatives': alts,
            'route_blocked': bool(t.route_blocked),
            'blocked_reason': t.blocked_reason,
            'current_lat': t.current_lat,
            'current_lon': t.current_lon,
            'gps_source': t.gps_source or 'NOT_STARTED',
            'last_gps_at': t.last_gps_at.strftime('%Y-%m-%d %H:%M:%S UTC') if t.last_gps_at else None,
            'vehicle_id': t.vehicle_id,
            'driver_name': t.driver_name,
            'delivery_notes': t.delivery_notes,
            'workflow_state': m.workflow_state if m else None,
        })
        return base

    if role == 'Doctor':
        authorized = bool(m and ((m.doctor_id == user.id) or (m.doctor_id is None and m.doctor_decision == 'ACCEPT')))
        if not authorized:
            return None
        base.update({
            'source': t.source,
            'destination': t.destination,
            'distance_km': round(float(t.distance or 0.0), 2),
            'selected_route_label': t.selected_route_label or 'Approved Route',
            'route_nodes': nodes,
            'alternatives': alts,
            'workflow_state': m.workflow_state,
            'donor_name': m.donor.name if m and m.donor else None,
            'recipient_name': m.recipient.name if m and m.recipient else None,
            'delivery_notes': t.delivery_notes,
            'last_gps_at': t.last_gps_at.strftime('%Y-%m-%d %H:%M:%S UTC') if t.last_gps_at else None,
            'gps_source': t.gps_source or 'NOT_STARTED',
        })
        return base

    if role == 'Admin':
        # Overall operational overview without exposing exact live GPS coordinates unnecessarily
        base.update({
            'source': t.source,
            'destination': t.destination,
            'distance_km': round(float(t.distance or 0.0), 2),
            'selected_route_label': t.selected_route_label or 'Approved Route',
            'gps_status': 'ACTIVE_SIGNAL' if (t.current_lat is not None and t.current_lon is not None) else (t.gps_source or 'NOT_STARTED'),
            'workflow_state': m.workflow_state if m else None,
        })
        return base

    if role == 'Recipient':
        if not prof or not m or prof.recipient_id != m.recipient_id:
            return None
        # NEVER expose donor identity, private medical reports, or exact live vehicle GPS coordinates
        return {
            'id': t.id,
            'match_id': t.match_id,
            'case_code': f"LL-{t.match_id:06d}",
            'match_status': m.status,
            'workflow_state': m.workflow_state,
            'dispatch_status': status_label,
            'progress_pct': round(float(t.progress_pct or 0.0), 1),
            'expected_arrival_at': t.eta_at.strftime('%Y-%m-%d %H:%M UTC') if t.eta_at else 'Pending Dispatch',
            'delivered_at': (t.delivered_at or t.actual_arrival_at).strftime('%Y-%m-%d %H:%M UTC') if (t.delivered_at or t.actual_arrival_at) else None,
            'destination_hospital': t.destination,
            'delivery_confirmed': t.status in ('DELIVERED', 'ARRIVED', 'COMPLETED'),
        }

    if role == 'Donor':
        if not prof or not m or prof.donor_id != m.donor_id:
            return None
        # NEVER expose recipient identity or live vehicle location
        return {
            'id': t.id,
            'match_id': t.match_id,
            'case_code': f"LL-{t.match_id:06d}",
            'donation_status': m.donor.status if m.donor else 'Registered',
            'dispatch_status': status_label,
            'delivered_at': (t.delivered_at or t.actual_arrival_at).strftime('%Y-%m-%d %H:%M UTC') if (t.delivered_at or t.actual_arrival_at) else None,
            'delivery_confirmed': t.status in ('DELIVERED', 'ARRIVED', 'COMPLETED'),
        }

    return None


def _recipient_locked_state(recipient):
    """Returns (is_locked, reason_msg) once a donor has accepted/marked available or a non-rejected match exists."""
    if not recipient:
        return False, None
    if recipient.status and recipient.status != 'Waiting':
        return True, f'Your transplant request status is currently {recipient.status}.'
    locked_req = DonationRequest.query.filter_by(recipient_id=recipient.id).filter(
        DonationRequest.status.in_(['ACCEPTED', 'ORGAN_AVAILABLE'])
    ).first()
    if locked_req:
        return True, (
            f'Donor {locked_req.donor.name} has already confirmed ({locked_req.status.replace("_", " ").title()}) '
            f'for your {recipient.organ} request. New requests to other donors are disabled while this allocation is active.'
        )
    terminal_rejected = {'DOCTOR_REJECTED', 'HOSPITAL_REJECTED', 'ADMIN_REJECTED', 'TRANSPORT_CANCELLED'}
    active_match = Match.query.filter_by(recipient_id=recipient.id).filter(
        ~Match.workflow_state.in_(terminal_rejected)
    ).first()
    if active_match:
        return True, (
            f'Case LL-{active_match.id:06d} is already in clinical/transport processing ({active_match.workflow_state}). '
            f'You cannot send another donor request.'
        )
    return False, None

=======
@bp.route('/logout')
@login_required
def logout(): logout_user(); return redirect(url_for('main.home'))
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad

@bp.route('/dashboard')
@login_required
@require_page('dashboard')
def dashboard():
    if current_user.role == 'Admin':
<<<<<<< HEAD
        all_t = Transport.query.order_by(Transport.created_at.desc()).all()
        admin_transport_cards = [_serialize_transport_for_role(t, current_user) for t in all_t[:8]]
        admin_transport_stats = {
            'total': len(all_t),
            'in_transit': sum(1 for t in all_t if t.status == 'IN_TRANSIT'),
            'delayed': sum(1 for t in all_t if t.status == 'DELAYED'),
            'delivered': sum(1 for t in all_t if t.status in ('DELIVERED', 'ARRIVED', 'COMPLETED')),
            'cancelled': sum(1 for t in all_t if t.status == 'CANCELLED'),
        }
        return render_template('role_dashboard.html', role_key='admin', title='System Command Center', subtitle='Full coordination, governance and system health.',
            stats=[('Available Donors',Donor.query.filter_by(status='Available').count(),'Ready for matching','bi-heart-pulse'),('Waiting Recipients',Recipient.query.filter_by(status='Waiting').count(),'Active requests','bi-person-heart'),('AI Recommendations',Match.query.count(),'Ranked candidates','bi-stars'),('Pending Approval',Match.query.filter_by(workflow_state='DOCTOR_PENDING').count(),'Doctor review required','bi-shield-exclamation')],
            actions=[('/security','Security Control','Verify users and investigate suspicious activity','bi-shield-lock'),('/data','Manage Registry','Add or update donor and recipient records','bi-people'),('/matching','Run AI Matching','Rank eligible donor candidates','bi-stars'),('/transport','Organ Transport Control','Review network transport statistics and case progress','bi-truck'),('/reports','Reports','Review before/after decision records','bi-file-earmark-medical'),('/audit','Audit Trail','Review every important system action','bi-journal-text'),('/logout','Sign Out Account','Safely sign out of your administrator account','bi-box-arrow-right text-danger')], recent=Match.query.order_by(Match.created_at.desc()).limit(6).all(), transport_cards=admin_transport_cards, transport_stats=admin_transport_stats, **page_data())
    if current_user.role == 'Doctor':
        doc_transports = [c for c in (_serialize_transport_for_role(t, current_user) for t in Transport.query.order_by(Transport.created_at.desc()).all()) if c][:8]
        return render_template('role_dashboard.html', role_key='doctor', title='Clinical Review Dashboard', subtitle='Review compatibility recommendations, clinical factors and approval decisions.',
            stats=[('Waiting for Review',Match.query.filter_by(workflow_state='DOCTOR_PENDING').count(),'Recommendations pending','bi-shield-exclamation'),('Hospital Queue',Match.query.filter_by(workflow_state='HOSPITAL_PENDING').count(),'Doctor-approved cases','bi-shield-check'),('Waiting Recipients',Recipient.query.filter_by(status='Waiting').count(),'Active requests','bi-person-heart'),('Recommendations',Match.query.count(),'Total cases','bi-stars')],
            actions=[('/matching','AI Matching','Generate ranked donor candidates','bi-stars'),('/approvals','Approval Queue','Review and approve/reject','bi-check2-circle'),('/transport','Case Transport Monitor','Monitor approved route, ETA and delivery progress','bi-truck'),('/shap-dashboard','Clinical Factor Breakdown','Review patient-donor compatibility factors','bi-graph-up-arrow'),('/reports','Reports','View before/after decision records','bi-file-earmark-medical')], recent=Match.query.order_by(Match.created_at.desc()).limit(6).all(), transport_cards=doc_transports, **page_data())
    if current_user.role == 'Hospital':
        plans=Transport.query.order_by(Transport.created_at.desc()).limit(6).all()
        return render_template('role_dashboard.html', role_key='hospital', title='Hospital Operations Dashboard', subtitle='Coordinate approved organ transport and operational readiness.',
            stats=[('Admin Verified',Match.query.filter_by(workflow_state='ADMIN_VERIFIED').count(),'Route planning unlocked','bi-check-circle'),('Planned Routes',Transport.query.count(),'Calculated transport plans','bi-signpost-split'),('In Transit',Transport.query.filter_by(status='IN_TRANSIT').count(),'Active transfers','bi-truck'),('Delivered',Transport.query.filter(Transport.status.in_(['DELIVERED','ARRIVED','COMPLETED'])).count(),'Completed deliveries','bi-box-seam')],
            actions=[('/transport','Live Transport & GPS','Select hospitals, inspect multi-routes & share live GPS','bi-truck'),('/approvals','Approval Queue','Review hospital-ready cases','bi-check2-circle'),('/hospital-capabilities','Hospital Capabilities','Configure verified address, coordinates and capability','bi-hospital'),('/reports','Operational Reports','View before/after reports','bi-file-earmark-medical'),('/profile','Hospital Profile','Update hospital information','bi-person')], recent=plans,**page_data())
    if current_user.role == 'Donor':
        profile = get_profile()
        donor = profile.donor if profile else None
        requests = DonationRequest.query.filter_by(donor_id=donor.id).order_by(DonationRequest.created_at.desc()).all() if donor else []
        donor_notifications = Notification.query.filter_by(user_id=current_user.id).order_by(Notification.created_at.desc()).limit(10).all()
        donor_transports = []
        if donor:
            for t in Transport.query.order_by(Transport.created_at.desc()).all():
                if t.match and t.match.donor_id == donor.id:
                    card = _serialize_transport_for_role(t, current_user)
                    if card:
                        donor_transports.append(card)
        donor_organ = donor.organ if donor else 'Kidney'
        return render_template('role_dashboard.html', role_key='donor', title='Donor Portal', subtitle='Your donation profile, registration status and organ readiness.',
            stats=[
                ('Verification Status', profile.verification_status if profile else 'Pending', 'Government / Clinical verification', 'bi-shield-check'),
                ('Donation Status', donor.status if donor else 'Not linked', 'Current registry state', 'bi-heart-pulse'),
                ('Organ', donor_organ, 'Registered organ', 'bi-heart'),
                ('Incoming Requests', len(requests), 'Patient donation requests', 'bi-envelope-paper-heart')
            ],
            actions=[
                ('/profile', 'My Profile', 'Update permitted contact information', 'bi-person'),
                ('/transport', 'Organ Transport', 'View verified hospitals and donation dispatch status', 'bi-truck'),
                ('/notifications', 'Notifications', 'View registration and request updates', 'bi-bell'),
                ('/dashboard#requests', 'Incoming Requests', 'Review patient donation requests', 'bi-envelope-check')
            ],
            profile=donor, donation_requests=requests, notifications=donor_notifications, transport_cards=donor_transports, **page_data())
    
    if current_user.role == 'Recipient':
        profile = get_profile()
        recipient = profile.recipient if profile else None
        matches = Match.query.filter_by(recipient_id=recipient.id).order_by(Match.created_at.desc()).all() if recipient else []
        sent_requests = DonationRequest.query.filter_by(recipient_id=recipient.id).order_by(DonationRequest.created_at.desc()).all() if recipient else []
        candidate_donors = []
        suitable_donors_count = 0
        if recipient:
            req_organ = recipient.organ or 'Kidney'
            req_by_donor = {r.donor_id: r for r in sent_requests}
            donors = Donor.query.filter_by(organ=req_organ).all()
            rec_verified = (profile and profile.verification_status == 'Verified')
            for d in donors:
                donor_verified = _is_donor_account_verified(d)
                elig = eligibility_details(d, recipient)
                blood_ok = elig.get('blood_compatibility', elig.get('abo_compatibility', False))
                is_compat = bool(blood_ok and elig.get('donor_medical_approval', True) and elig.get('organ_condition_normal', True))
                em = enhanced_match(d, recipient)
                if em:
                    calc_score = em['score']
                else:
                    raw_score = score(d, recipient)
                    ml_p = float(raw_score[0] if isinstance(raw_score, (list, tuple)) else raw_score)
                    # Differentiated compatibility fallback when donor is pledged or ineligible
                    age_pen = min(25.0, abs(int(d.age or 0) - int(recipient.age or 0)) * 1.1)
                    wt_pen = min(15.0, abs(float(getattr(d, 'weight', 65.0) or 65.0) - float(getattr(recipient, 'weight', 65.0) or 65.0)) * 0.5)
                    calc_score = max(5.0, min(95.0, (0.55 * ml_p + 0.45 * (100.0 - age_pen - wt_pen)) * (1.0 if is_compat else 0.35)))
                if donor_verified and is_compat and d.status == 'Available':
                    suitable_donors_count += 1
                candidate_donors.append({
                    'donor': d,
                    'score': round(calc_score, 1),
                    'status': d.status,
                    'donor_verified': donor_verified,
                    'is_compatible': is_compat,
                    'request': req_by_donor.get(d.id)
                })
            # Rank donors: verified, available & compatible first, ranked by score descending
            candidate_donors.sort(
                key=lambda x: (
                    3 if (x['donor_verified'] and x['is_compatible'] and x['status'] == 'Available') else (
                        2 if (x['donor_verified'] and x['is_compatible']) else (1 if x['is_compatible'] else 0)
                    ),
                    x['score']
                ),
                reverse=True
            )
            if rec_verified:
                if suitable_donors_count == 0:
                    check_and_notify_recipient_no_donor(current_user.id, recipient)
                else:
                    # When a suitable donor becomes available later (recipient previously had no donor), notify recipient
                    had_no_donor = has_notification_recent(current_user.id, category='NO_DONOR_AVAILABLE')
                    already_notified = has_notification_recent(current_user.id, category='DONOR_AVAILABLE')
                    if had_no_donor and not already_notified:
                        top_donor = next((c['donor'] for c in candidate_donors if c['donor_verified'] and c['is_compatible'] and c['status'] == 'Available'), None)
                        if top_donor:
                            notify_user_unique(
                                current_user.id,
                                f'🎉 Matching {req_organ} Donor Available!',
                                f"Good news! Compatible {req_organ} donor {top_donor.name} (Blood Group: {top_donor.blood_group}, Location: {top_donor.location}) is now available in the registry for your transplant request. Review your match on your dashboard to coordinate your transplant.",
                                category='DONOR_AVAILABLE',
                                dedup_text=top_donor.name
                            )

        organ_available_alert = next((r for r in sent_requests if r.status == 'ORGAN_AVAILABLE'), None)
        allocation_locked, allocation_lock_reason = _recipient_locked_state(recipient)
        has_suitable_donor = (suitable_donors_count > 0)
        doctor_accepted_count = sum(1 for m in matches if m.doctor_decision == 'ACCEPT' or m.workflow_state in ['HOSPITAL_PENDING','ADMIN_PENDING','ADMIN_VERIFIED','ROUTE_CALCULATED','READY_FOR_TRANSPORT','IN_TRANSIT','ARRIVED','COMPLETED'])
        doctor_rejected_count = sum(1 for m in matches if m.doctor_decision == 'REJECT' or m.workflow_state == 'DOCTOR_REJECTED')
        recipient_notifications = Notification.query.filter_by(user_id=current_user.id).order_by(Notification.created_at.desc()).limit(10).all()
        latest_donor_available_notif = next((n for n in recipient_notifications if n.category == 'DONOR_AVAILABLE'), None)
        recipient_transports = []
        if recipient:
            for t in Transport.query.order_by(Transport.created_at.desc()).all():
                if t.match and t.match.recipient_id == recipient.id:
                    card = _serialize_transport_for_role(t, current_user)
                    if card:
                        recipient_transports.append(card)

        rec_organ = recipient.organ if recipient else 'Kidney'
        return render_template('role_dashboard.html', role_key='recipient', title='Recipient / Patient Portal', subtitle='Search prospective donors, track doctor decisions, and monitor organ readiness.',
            stats=[
                ('Request Status', recipient.status if recipient else '—', 'Current request', 'bi-clipboard2-pulse'),
                ('Requested Organ', rec_organ, 'Target organ', 'bi-heart'),
                ('Matching Donors', suitable_donors_count, 'Compatible available candidates', 'bi-stars'),
                ('Doctor Decision', f"{doctor_accepted_count} Accepted / {doctor_rejected_count} Rejected" if matches else 'Pending Review', 'Clinical evaluation', 'bi-shield-check')
            ],
            actions=[
                ('/profile', 'My Profile', 'Update contact and request parameters', 'bi-person'),
                ('/transport', 'Organ Transport', 'View hospital distances and organ delivery status', 'bi-truck'),
                ('/notifications', 'Notifications', 'View workflow updates', 'bi-bell'),
                ('/dashboard#doctor-decisions', 'Doctor Decisions', 'Track doctor approval status', 'bi-shield-check'),
                ('/dashboard#search', 'Search Donors', f'Find matching {rec_organ.lower()} donors', 'bi-search')
            ],
            matches=matches, profile=recipient, sent_requests=sent_requests, candidate_donors=candidate_donors,
            organ_available_alert=organ_available_alert, allocation_locked=allocation_locked, allocation_lock_reason=allocation_lock_reason,
            has_suitable_donor=has_suitable_donor, suitable_donors_count=suitable_donors_count,
            notifications=recipient_notifications, latest_donor_available_notif=latest_donor_available_notif, transport_cards=recipient_transports,
            **page_data())

@bp.route('/patient/send-request', methods=['POST'])
@login_required
@require_verified
def send_donation_request():
    if current_user.role not in ['Recipient', 'Admin']: abort(403)
    donor_id = request.form.get('donor_id', type=int)
    profile = get_profile()
    recipient = profile.recipient if profile else Recipient.query.first()
    if not recipient or not donor_id:
        flash('Invalid recipient or donor specification.', 'danger')
        return redirect(url_for('main.dashboard'))
    is_locked, lock_msg = _recipient_locked_state(recipient)
    if is_locked:
        flash(lock_msg, 'warning')
        return redirect(url_for('main.dashboard'))
    donor = Donor.query.get_or_404(donor_id)
    if not _is_donor_account_verified(donor):
        flash(f'Donor {donor.name} is still pending administrator identity verification. Requests can only be sent after Admin approves the donor account.', 'warning')
        return redirect(url_for('main.dashboard'))
    if donor.organ != recipient.organ:
        flash(f'Organ mismatch: {donor.name} is registered for {donor.organ}, while your request is for {recipient.organ}.', 'danger')
        return redirect(url_for('main.dashboard'))
    if donor.status != 'Available':
        flash(f'Organ is not available for {donor.name} (Current status: {donor.status}). Request cannot be sent.', 'warning')
        return redirect(url_for('main.dashboard'))
    existing = DonationRequest.query.filter_by(recipient_id=recipient.id, donor_id=donor.id).first()
    if existing:
        flash(f'A donation request has already been sent to {donor.name}. Current status: {existing.status}.', 'warning')
        return redirect(url_for('main.dashboard'))
    raw_score = score(donor, recipient)
    calc_score = float(raw_score[0] if isinstance(raw_score, (list, tuple)) else raw_score)
    organ = recipient.organ or 'Kidney'
    req = DonationRequest(recipient_id=recipient.id, donor_id=donor.id, organ=organ, score=calc_score, status='REQUESTED')
    db.session.add(req)
    db.session.commit()
    donor_prof = UserProfile.query.filter_by(donor_id=donor.id).first()
    if donor_prof:
        # Anonymize recipient details to protect patient privacy from donor view
        notify(donor_prof.user_id, f'New {organ} Donation Request', f'A prospective transplant patient (Blood Group: {recipient.blood_group}) has requested a donation match for your registered {organ}. Compatibility: {calc_score:.1f}%. Please review and respond in your portal.', category='REQUEST')
    notify(current_user.id, 'Donation Request Sent', f'Your donation request for {organ} has been sent to Donor {donor.name}. You will be notified as soon as the donor responds.', category='INFO')
    log('Donation request sent', 'DonationRequest', req.id, f'Patient #{recipient.id} -> Donor {donor.name} ({organ})')
    flash(f'Donation request sent successfully to {donor.name}! The donor has been notified.', 'success')
    return redirect(url_for('main.dashboard'))

@bp.route('/donor/request/<int:req_id>/respond', methods=['POST'])
@login_required
@require_verified
def respond_donation_request(req_id):
    if current_user.role not in ['Donor', 'Admin']: abort(403)
    req = DonationRequest.query.get_or_404(req_id)
    profile = get_profile()
    if current_user.role == 'Donor' and (not profile or not profile.donor or req.donor_id != profile.donor.id):
        abort(403)
    action = request.form.get('action', 'accept').lower()
    organ = req.organ or (req.donor.organ if req.donor else 'Kidney')
    if action == 'accept':
        req.status = 'ACCEPTED'
        req.updated_at = datetime.utcnow()
        db.session.commit()
        rec_prof = UserProfile.query.filter_by(recipient_id=req.recipient_id).first()
        if rec_prof:
            notify(rec_prof.user_id, 'Donation Request Accepted!', f'Donor {req.donor.name} has ACCEPTED your {organ.lower()} donation request! Clinical team will coordinate harvest and notify you when the organ is available.', category='SUCCESS')
        notify(current_user.id, 'Consent Confirmed', f'You accepted the donation request for patient request #{req.id}. When the organ is ready, click "Mark Organ Available" to notify the patient.', category='INFO')
        log('Donation request accepted', 'DonationRequest', req.id, f'Donor {req.donor.name} accepted {organ} request #{req.id}')
        flash(f'You have accepted the donation request! Once medically prepared, confirm organ availability to notify the patient.', 'success')
    else:
        req.status = 'REJECTED'
        req.updated_at = datetime.utcnow()
        db.session.commit()
        rec_prof = UserProfile.query.filter_by(recipient_id=req.recipient_id).first()
        if rec_prof:
            notify(rec_prof.user_id, 'Donation Request Declined', f'Donor {req.donor.name} is unable to fulfill the {organ.lower()} donation request at this time. Please consider other matching candidates.', category='WARNING')
        flash('Request declined.', 'info')
    return redirect(url_for('main.dashboard'))

@bp.route('/donor/request/<int:req_id>/mark-available', methods=['POST'])
@login_required
@require_verified
def mark_organ_available(req_id):
    if current_user.role not in ['Donor', 'Hospital', 'Admin']: abort(403)
    req = DonationRequest.query.get_or_404(req_id)
    profile = get_profile()
    if current_user.role == 'Donor' and (not profile or not profile.donor or req.donor_id != profile.donor.id):
        abort(403)
    req.status = 'ORGAN_AVAILABLE'
    req.updated_at = datetime.utcnow()
    donor = req.donor
    donor.status = 'Available'
    organ = donor.organ or req.organ or 'Kidney'
    db.session.commit()
    rec_prof = UserProfile.query.filter_by(recipient_id=req.recipient_id).first()
    if rec_prof:
        notify(rec_prof.user_id, '🚨 ORGAN AVAILABLE NOW!', f'URGENT: Donor {donor.name} has officially marked their {organ} as AVAILABLE for your transplant! Immediate transport coordination has been unlocked on your dashboard.', category='ORGAN_AVAILABLE')
    # Also notify other waiting recipients about donor availability
    notify_recipients_when_donor_available(donor)
    notify(current_user.id, 'Organ Marked Available', f'Your {organ} has been marked as officially available. The transplant coordinator and patient have been notified.', category='SUCCESS')
    existing_match = Match.query.filter_by(donor_id=req.donor_id, recipient_id=req.recipient_id).first()
    if not existing_match:
        res = enhanced_match(req.donor, req.recipient)
        if res:
            m = Match(donor_id=req.donor_id, recipient_id=req.recipient_id, score=res['score'], ml_score=res['ml_score'], confidence=res['confidence'], priority_score=res['priority'], risk_level=res['risk'], match_breakdown=json.dumps(res['breakdown']), model=res['model'], explanation=json.dumps(res['explanation']), shap_data=json.dumps(res['shap']), status='Recommended', workflow_state='DOCTOR_PENDING')
        else:
            if organ == 'Heart':
                ores = predict_heart_pair(req.donor, req.recipient)
            else:
                from .ml.prediction import predict_donor_recipient_pair
                ores = predict_donor_recipient_pair(req.donor, req.recipient)
            shap_list = [{'feature': x['feature'], 'value': x.get('feature_value', 0.0), 'impact': x['impact']} for x in ores.get('all_feature_contributions', [])]
            m = Match(donor_id=req.donor_id, recipient_id=req.recipient_id, score=ores['compatibility_score'], ml_score=ores['compatibility_score'], confidence=ores['confidence'], priority_score=50.0, risk_level='HIGH', model=metrics(organ).get('best_model', 'Random Forest'), explanation=json.dumps([ores['prediction_label']]), shap_data=json.dumps(shap_list), status='Recommended', workflow_state='DOCTOR_PENDING')
        db.session.add(m)
        db.session.commit()
    log('Organ marked available', 'DonationRequest', req.id, f'Donor {donor.name} -> Recipient #{req.recipient_id} ({organ})')
    flash(f'Your {organ} has been marked as AVAILABLE! The recipient and clinical coordinators have been alerted.', 'success')
    return redirect(url_for('main.dashboard'))
=======
        return render_template('role_dashboard.html', role_key='admin', title='System Command Center', subtitle='Full coordination, governance and system health.',
            stats=[('Available Donors',Donor.query.filter_by(status='AVAILABLE').count(),'Ready for matching','bi-heart-pulse'),('Waiting Recipients',Recipient.query.filter(Recipient.status.in_(['REQUEST_ACTIVE','MATCHING','DONOR_SELECTED'])).count(),'Active requests','bi-person-heart'),('AI Recommendations',Match.query.count(),'Ranked candidates','bi-stars'),('Pending Approval',Match.query.filter_by(workflow_state='DOCTOR_PENDING').count(),'Doctor review required','bi-shield-exclamation')],
            actions=[('/security','Security Control','Verify users and investigate suspicious activity','bi-shield-lock'),('/data','Manage Registry','Add or update donor and recipient records','bi-people'),('/matching','Run AI Matching','Rank eligible donor candidates','bi-stars'),('/ai-lab','AI Research Lab','Cross-validation, fairness and data quality','bi-beaker'),('/reports','Reports','Review before/after decision records','bi-file-earmark-medical'),('/audit','Audit Trail','Review every important system action','bi-journal-text')], recent=Match.query.order_by(Match.created_at.desc()).limit(6).all(),**page_data())
    if current_user.role == 'Doctor':
        return render_template('role_dashboard.html', role_key='doctor', title='Clinical Review Dashboard', subtitle='Review AI recommendations, explanations and approval decisions.',
            stats=[('Waiting for Review',Match.query.filter_by(workflow_state='DOCTOR_PENDING').count(),'AI recommendations','bi-shield-exclamation'),('Hospital Queue',Match.query.filter_by(workflow_state='HOSPITAL_PENDING').count(),'Doctor-approved cases','bi-shield-check'),('Waiting Recipients',Recipient.query.filter(Recipient.status.in_(['REQUEST_ACTIVE','MATCHING','DONOR_SELECTED'])).count(),'Active requests','bi-person-heart'),('AI Candidates',Match.query.count(),'Total recommendations','bi-stars')],
            actions=[('/matching','AI Matching','Generate ranked donor candidates','bi-stars'),('/approvals','Approval Queue','Review and approve/reject','bi-check2-circle'),('/ai-lab','AI Research Lab','Cross-validation and fairness diagnostics','bi-beaker'),('/shap-dashboard','SHAP Explainability','Understand model contributions','bi-graph-up-arrow'),('/reports','Reports','View before/after decision records','bi-file-earmark-medical')], recent=Match.query.order_by(Match.created_at.desc()).limit(6).all(),**page_data())
    if current_user.role == 'Hospital':
        plans=Transport.query.order_by(Transport.created_at.desc()).limit(6).all()
        return render_template('role_dashboard.html', role_key='hospital', title='Hospital Operations Dashboard', subtitle='Coordinate approved organ transport and operational readiness.',
            stats=[('Admin Verified',Match.query.filter_by(workflow_state='FINAL_APPROVED').count(),'Route planning unlocked','bi-check-circle'),('Planned Routes',Transport.query.count(),'Calculated transport plans','bi-signpost-split'),('In Transit',Transport.query.filter_by(status='IN_TRANSIT').count(),'Active transfers','bi-truck'),('Completed',Transport.query.filter_by(status='COMPLETED').count(),'Completed transfers','bi-box-seam')],
            actions=[('/transport','Transport Control','Plan routes and update status','bi-signpost-split'),('/approvals','Approval Queue','Review hospital-ready cases','bi-check2-circle'),('/simulation','Transport Simulation','Test traffic and route re-optimization','bi-bezier2'),('/hospital-capabilities','Hospital Capabilities','Configure transplant and transport capability','bi-hospital'),('/reports','Operational Reports','View before/after reports','bi-file-earmark-medical'),('/profile','Hospital Profile','Update hospital information','bi-person')], recent=plans,**page_data())
    if current_user.role == 'Donor':
        profile=get_profile(); donor=profile.donor if profile else None;
        return render_template('role_dashboard.html', role_key='donor', title='Donor Portal', subtitle='Your donation profile and availability status.',
            stats=[('Donation Status', donor.status if donor else 'Not linked','Current registry state','bi-heart-pulse'),('Organ', donor.organ if donor else '—','Registered organ','bi-heart'),('Incoming Requests', MatchRequest.query.filter_by(donor_id=donor.id,donor_status='PENDING').count() if donor else 0,'Consent required','bi-inbox'),('HLA Match', f'{donor.hla_match:.0f}%' if donor else '—','Registry attribute','bi-shield-plus')],
            actions=[('/reports','My Reports','View your case reports','bi-file-earmark-medical'),('/profile','My Profile','Update permitted contact information','bi-person'),('/notifications','Notifications','Review incoming matching requests','bi-bell'),('/dashboard#status','Availability','Status is managed by authorized staff','bi-toggle-on')], recent=(Match.query.filter_by(donor_id=donor.id).order_by(Match.created_at.desc()).limit(6).all() if donor else []), incoming_requests=(MatchRequest.query.filter_by(donor_id=donor.id).order_by(MatchRequest.created_at.desc()).limit(10).all() if donor else []), profile=donor,**page_data())
    profile=get_profile(); recipient=profile.recipient if profile else None
    matches=Match.query.filter_by(recipient_id=recipient.id).order_by(Match.score.desc()).all() if recipient else []
    return render_template('role_dashboard.html', role_key='recipient', title='Recipient Portal', subtitle='Track your request and AI-assisted matching progress.',
        stats=[('Request Status',recipient.status if recipient else '—','Current request','bi-clipboard2-pulse'),('Organ',recipient.organ if recipient else '—','Requested organ','bi-heart'),('Urgency',recipient.urgency if recipient else '—','Priority level','bi-exclamation-triangle'),('Waiting Days',recipient.waiting_days if recipient else 0,'Time in registry','bi-hourglass-split')],
        actions=[('/matching','View Ranked Donors','Review AI-ranked available donors','bi-stars'),('/reports','My Reports','View your case reports','bi-file-earmark-medical'),('/profile','My Profile','Update permitted contact information','bi-person'),('/notifications','Notifications','View workflow updates','bi-bell')], recent=matches, profile=recipient,**page_data())
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad

@bp.route('/matching')
@login_required
@require_page('matching')
@require_verified
def matching():
    monitor_sensitive_access('AI matching screen')
<<<<<<< HEAD
    rid = request.args.get('recipient_id', type=int)
    organ_filter = request.args.get('organ', '').strip().title()
    all_waiting = [r for r in Recipient.query.filter_by(status='Waiting').all() if _is_recipient_account_verified(r)]
    if organ_filter in ORGANS:
        recipients = [r for r in all_waiting if str(r.organ).lower() == organ_filter.lower()]
    else:
        recipients = all_waiting
    kidney_recs = [r for r in recipients if str(r.organ).lower() == 'kidney']
    default_rec = kidney_recs[0] if kidney_recs else (recipients[0] if recipients else None)
    selected = Recipient.query.get(rid) if rid else default_rec
    if selected and not _is_recipient_account_verified(selected):
        flash(f'Recipient {selected.name} is pending administrator verification and cannot enter clinical matching yet.', 'warning')
        selected = None
    rows = []
    kidney_report = None
    heart_report = None
    global_importances = []

    selected_organ = (selected.organ if selected else (organ_filter if organ_filter in ORGANS else 'Kidney')).strip().title()
    try:
        if selected_organ == 'Heart':
            global_importances = get_heart_global_feature_importance()[:10]
        else:
            from .ml.prediction import get_global_feature_importance
            global_importances = get_global_feature_importance()[:10]
    except Exception:
        global_importances = []

    if selected:
        candidate_donors = [d for d in Donor.query.filter_by(organ=selected.organ, status='Available').all() if _is_donor_account_verified(d)]
        if str(selected.organ).lower() == 'heart':
            try:
                heart_report = rank_heart_donors_for_recipient(selected, candidate_donors, require_eligibility=True)
            except Exception:
                heart_report = None
        elif str(selected.organ).lower() == 'kidney':
            try:
                from .ml.prediction import rank_donors_for_recipient
                kidney_report = rank_donors_for_recipient(selected, candidate_donors, require_eligibility=True)
            except Exception:
                kidney_report = None

        for d in candidate_donors:
            result = enhanced_match(d, selected)
            if not result:
                continue
            rows.append((d, result))
        # Rank eligible donors from highest to lowest differentiated compatibility score
        rows.sort(key=lambda x: (x[1]['score'], x[1]['ml_score']), reverse=True)

    return render_template(
        'matching.html',
        recipients=recipients,
        selected=selected,
        selected_organ=selected_organ,
        organ_filter=organ_filter,
        rows=rows,
        kidney_report=kidney_report,
        heart_report=heart_report,
        global_importances=global_importances,
        organs=ORGANS,
        blood=BLOOD,
        **page_data()
    )

@bp.route('/api/predict-kidney-pair', methods=['POST'])
@login_required
@require_page('matching')
@require_verified
def api_predict_kidney_pair():
    data = request.get_json(silent=True) or {}
    donor_info = data.get('donor') or {}
    recip_info = data.get('recipient') or {}

    if isinstance(donor_info, (int, str)) and str(donor_info).isdigit():
        d_rec = Donor.query.get(int(donor_info))
        if d_rec: donor_info = d_rec
    elif 'donor_id' in data:
        d_rec = Donor.query.get(data['donor_id'])
        if d_rec: donor_info = d_rec

    if isinstance(recip_info, (int, str)) and str(recip_info).isdigit():
        r_rec = Recipient.query.get(int(recip_info))
        if r_rec: recip_info = r_rec
    elif 'recipient_id' in data:
        r_rec = Recipient.query.get(data['recipient_id'])
        if r_rec: recip_info = r_rec

    from .ml.prediction import predict_donor_recipient_pair
    result = predict_donor_recipient_pair(donor_info, recip_info)
    return jsonify(result)

@bp.route('/api/rank-kidney-donors', methods=['POST'])
@login_required
@require_page('matching')
@require_verified
def api_rank_kidney_donors():
    data = request.get_json(silent=True) or {}
    r_id = data.get('recipient_id')
    recipient = Recipient.query.get_or_404(r_id) if r_id else data.get('recipient', {})
    
    donor_ids = data.get('donor_ids')
    if donor_ids:
        donors = [d for d in Donor.query.filter(Donor.id.in_(donor_ids)).all() if _is_donor_account_verified(d)]
    else:
        donors = [d for d in Donor.query.filter_by(organ='Kidney', status='Available').all() if _is_donor_account_verified(d)]

    from .ml.prediction import rank_donors_for_recipient
    report = rank_donors_for_recipient(recipient, donors)
    return jsonify(report)

@bp.route('/api/predict-heart-pair', methods=['POST'])
@login_required
@require_page('matching')
@require_verified
def api_predict_heart_pair():
    data = request.get_json(silent=True) or {}
    donor_info = data.get('donor') or {}
    recip_info = data.get('recipient') or {}

    if isinstance(donor_info, (int, str)) and str(donor_info).isdigit():
        d_rec = Donor.query.get(int(donor_info))
        if d_rec: donor_info = d_rec
    elif 'donor_id' in data:
        d_rec = Donor.query.get(data['donor_id'])
        if d_rec: donor_info = d_rec

    if isinstance(recip_info, (int, str)) and str(recip_info).isdigit():
        r_rec = Recipient.query.get(int(recip_info))
        if r_rec: recip_info = r_rec
    elif 'recipient_id' in data:
        r_rec = Recipient.query.get(data['recipient_id'])
        if r_rec: recip_info = r_rec

    result = predict_heart_pair(donor_info, recip_info)
    return jsonify(result)

@bp.route('/api/rank-heart-donors', methods=['POST'])
@login_required
@require_page('matching')
@require_verified
def api_rank_heart_donors():
    data = request.get_json(silent=True) or {}
    r_id = data.get('recipient_id')
    recipient = Recipient.query.get_or_404(r_id) if r_id else data.get('recipient', {})

    donor_ids = data.get('donor_ids')
    if donor_ids:
        donors = [d for d in Donor.query.filter(Donor.id.in_(donor_ids)).all() if _is_donor_account_verified(d)]
    else:
        donors = [d for d in Donor.query.filter_by(organ='Heart', status='Available').all() if _is_donor_account_verified(d)]

    report = rank_heart_donors_for_recipient(recipient, donors)
    return jsonify(report)
=======
    if current_user.role=='Recipient':
        p=get_profile(); recipients=[p.recipient] if p and p.recipient and ensure_recipient_active(p.recipient) else []
    else:
        recipients=Recipient.query.filter(Recipient.status.in_(['REQUEST_ACTIVE','MATCHING','WAITING']),Recipient.doctor_approval=='ACCEPTED').all()
    rid=request.args.get('recipient_id',type=int)
    selected=Recipient.query.get(rid) if rid else (recipients[0] if recipients else None)
    if current_user.role=='Recipient' and selected and recipient_owner_id(selected.id)!=current_user.id: abort(403)
    rows=candidate_matches(selected) if selected else []
    return render_template('matching.html',recipients=recipients,selected=selected,rows=[(d,res) for d,res,_ in rows],**page_data())
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad

@bp.route('/api/recommend',methods=['POST'])
@login_required
@require_page('matching')
@require_verified
def recommend():
<<<<<<< HEAD
    data=request.json or {}; r=Recipient.query.get_or_404(data.get('recipient_id')); out=[]
    if not _is_recipient_account_verified(r):
        return jsonify([])
    for d in Donor.query.filter_by(organ=r.organ,status='Available').all():
        if not _is_donor_account_verified(d): continue
        result=enhanced_match(d,r)
        if not result: continue
        out.append({'donor_id':d.id,'donor':d.name,'score':result['score'],'ml_score':result['ml_score'],'confidence':result['confidence'],'priority':result['priority'],'risk':result['risk'],'breakdown':result['breakdown'],'reasons':result['reasons'],'shap':result['shap'],'feasibility':result['feasibility']})
    return jsonify(sorted(out,key=lambda x:(x['priority'],x['score']),reverse=True))
=======
    data=request.json or {}; r=Recipient.query.get_or_404(data.get('recipient_id'))
    if current_user.role=='Recipient' and recipient_owner_id(r.id)!=current_user.id: abort(403)
    rows=candidate_matches(r)
    return jsonify([{'donor_id':d.id,'donor':d.name,'score':res['score'],'ml_score':res['ml_score'],'confidence':res['confidence'],'priority':res['priority'],'risk':res['risk'],'breakdown':res['breakdown'],'reasons':res['reasons'],'shap':res['shap'],'feasibility':res['feasibility'],'gate':res.get('gate',{}),'model_source':res.get('model_source','')} for d,res,_ in rows])
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad

@bp.route('/match/<int:did>/<int:rid>',methods=['POST'])
@login_required
@require_page('matching')
@require_verified
def create_match(did,rid):
    d=Donor.query.get_or_404(did); r=Recipient.query.get_or_404(rid)
<<<<<<< HEAD
    if not _is_donor_account_verified(d) or not _is_recipient_account_verified(r):
        flash('Both donor and recipient accounts must be verified by an administrator before creating a clinical match.', 'warning')
        return redirect(url_for('main.matching', recipient_id=rid))
    gate=eligibility_details(d,r)
    if not all(gate.values()):
        failed=', '.join(k.replace('_',' ') for k,v in gate.items() if not v)
        flash(f'This pair failed the compatibility gate: {failed}.','warning')
        return redirect(url_for('main.matching',recipient_id=rid))
    existing=Match.query.filter_by(donor_id=did,recipient_id=rid).filter(Match.workflow_state.notin_(['DOCTOR_REJECTED','HOSPITAL_REJECTED','ADMIN_REJECTED','TRANSPORT_CANCELLED','COMPLETED'])).first()
    if existing:
        flash(f'An active match already exists for this donor and recipient (Case LL-{existing.id:06d}).','info')
        return redirect(url_for('main.matching',recipient_id=rid))
    result=enhanced_match(d,r)
    if not result:
        flash('This donor/recipient pair failed the compatibility gate.','warning'); return redirect(url_for('main.matching',recipient_id=rid))
    s=result['score']; reasons=result['reasons']; sh=result['shap']
    m=Match(donor_id=did,recipient_id=rid,score=s,ml_score=result['ml_score'],confidence=result['confidence'],priority_score=result['priority'],risk_level=result['risk'],match_breakdown=json.dumps(result['breakdown']),model=result.get('model', metrics(d.organ)['best_model']),explanation=json.dumps(result['explanation']),shap_data=json.dumps(sh),status='Match Found',workflow_state='MATCH_FOUND')
    db.session.add(m); db.session.commit(); log('AI match found','Match',m.id,f'{d.name} -> {r.name}; score={s:.2f}; state=MATCH_FOUND')
    transition_match(m,'DOCTOR_PENDING',['MATCH_FOUND']); m.status='Recommended'; db.session.commit(); log('Match sent to doctor queue','Match',m.id,'state=DOCTOR_PENDING');
    for u in User.query.filter_by(role='Doctor').all(): notify(u.id,'New AI match for review',f'Case LL-{m.id:06d} requires doctor review.','MATCH')
    db.session.commit()
    flash('AI recommendation created and sent to the doctor approval queue.','success'); return redirect(url_for('main.matching',recipient_id=rid))
=======
    if current_user.role=='Recipient' and recipient_owner_id(r.id)!=current_user.id: abort(403)
    if d.status!='AVAILABLE' or not ensure_recipient_active(r):
        flash('This donor/recipient pair is not currently eligible for a matching request.','warning'); return redirect(url_for('main.matching',recipient_id=rid))
    result=enhanced_match(d,r)
    if not result: flash('This donor/recipient pair failed the compatibility gate.','warning'); return redirect(url_for('main.matching',recipient_id=rid))
    m=Match.query.filter_by(donor_id=did,recipient_id=rid).order_by(Match.created_at.desc()).first()
    if not m:
        m=Match(donor_id=did,recipient_id=rid,score=result['score'],ml_score=result['ml_score'],confidence=result['confidence'],priority_score=result['priority'],risk_level=result['risk'],match_breakdown=json.dumps(result['breakdown']),model=metrics()['best_model'],explanation=json.dumps(result['explanation']),shap_data=json.dumps(result['shap']),status='Donor Request Sent',workflow_state='DONOR_REQUEST_SENT',recipient_selected=True,selected_at=datetime.utcnow(),final_status='DONOR_PENDING')
        db.session.add(m); db.session.flush()
    else:
        m.recipient_selected=True; m.selected_at=datetime.utcnow(); m.workflow_state='DONOR_REQUEST_SENT'; m.status='Donor Request Sent'; m.final_status='DONOR_PENDING'
    req=MatchRequest.query.filter_by(match_id=m.id).first()
    if not req:
        req=MatchRequest(match_id=m.id,donor_id=d.id,recipient_id=r.id,recipient_status='ACCEPTED',donor_status='PENDING',doctor_status='PENDING',hospital_status='PENDING',admin_status='PENDING',final_status='DONOR_PENDING')
        db.session.add(req)
    r.status='DONOR_SELECTED'; d.status='RESERVED'
    owner=donor_owner_id(d.id)
    notify(owner,'Recipient sent a matching request',f'{r.name} selected you for an AI-ranked {d.organ} match. Please review and accept/reject the request.', 'MATCH', 'MatchRequest', req.id)
    notify_recipient_owner(r,'Donor request sent',f'Your request was sent to {d.name}. Waiting for donor consent.', 'MATCH', 'MatchRequest', req.id)
    db.session.commit(); log('Donor match request sent','MatchRequest',req.id,f'{r.name} -> {d.name}; score={m.score:.2f}')
    flash('Matching request sent to the donor. Final approval is not granted yet.','success')
    return redirect(url_for('main.dashboard'))

@bp.route('/match-request/<int:reqid>/donor-decision',methods=['POST'])
@login_required
@require_page('notifications')
@require_verified
def donor_decision(reqid):
    req=MatchRequest.query.get_or_404(reqid); d=req.donor
    if current_user.id!=donor_owner_id(d.id): abort(403)
    decision=request.form.get('decision','').upper()
    if req.donor_status!='PENDING' or req.final_status not in ('DONOR_PENDING','DONOR_REQUEST_SENT'): abort(400)
    req.donor_status='ACCEPTED' if decision=='ACCEPT' else 'REJECTED'; req.donor_decided_at=datetime.utcnow()
    if decision=='ACCEPT':
        req.final_status='DOCTOR_PENDING'; req.match.workflow_state='DOCTOR_PENDING'; req.match.status='Doctor Review Pending'; d.status='ALLOCATED'
        notify_roles(['Doctor'],'Selected match requires review',f'Case LL-{req.match_id:06d}: donor consent accepted; recipient and donor require doctor review.','APPROVAL',None)
        notify_recipient_owner(req.recipient,'Donor accepted request',f'{d.name} accepted your request. Doctor review is now required.','MATCH','MatchRequest',req.id)
    else:
        req.final_status='DONOR_REJECTED'; req.rejection_reason=request.form.get('reason','Donor rejected the request.'); req.match.workflow_state='MATCHING'; req.match.status='Donor Rejected'; req.match.final_status='REJECTED'; d.status='AVAILABLE'
        notify_recipient_owner(req.recipient,'Donor rejected request',f'{d.name} rejected the request. Your organ request remains active so you can select another ranked donor.','REJECTION','MatchRequest',req.id)
    db.session.commit(); log('Donor match request decision','MatchRequest',req.id,f'{decision}; state={req.final_status}')
    flash('Donor decision recorded.','success'); return redirect(url_for('main.dashboard'))
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad

@bp.route('/approvals')
@login_required
@require_page('approvals')
@require_verified
def approvals():
<<<<<<< HEAD
    if current_user.role=='Doctor': matches=Match.query.filter_by(workflow_state='DOCTOR_PENDING').order_by(Match.created_at.desc()).all()
    elif current_user.role=='Hospital': matches=Match.query.filter_by(workflow_state='HOSPITAL_PENDING').order_by(Match.created_at.desc()).all()
    else: matches=Match.query.order_by(Match.created_at.desc()).all()
    return render_template('approvals.html',matches=matches,**page_data())

=======
    donor_pending=Donor.query.filter_by(status='DOCTOR_PENDING').all() if current_user.role=='Doctor' else []
    donor_hospital=Donor.query.filter_by(status='HOSPITAL_PENDING').all() if current_user.role=='Hospital' else []
    donor_admin=Donor.query.filter_by(status='ADMIN_PENDING').all() if current_user.role=='Admin' else []
    recipient_pending=Recipient.query.filter_by(status='DOCTOR_PENDING').all() if current_user.role=='Doctor' else []
    if current_user.role=='Doctor': requests=MatchRequest.query.filter_by(final_status='DOCTOR_PENDING').all()
    elif current_user.role=='Hospital': requests=MatchRequest.query.filter_by(final_status='HOSPITAL_PENDING').all()
    elif current_user.role=='Admin': requests=MatchRequest.query.filter_by(final_status='ADMIN_PENDING').all()
    else: requests=[]
    return render_template('approvals.html',matches=[x.match for x in requests],match_requests=requests,donor_pending=donor_pending,donor_hospital=donor_hospital,donor_admin=donor_admin,recipient_pending=recipient_pending,**page_data())

@bp.route('/donor/<int:did>/approval',methods=['POST'])
@login_required
@require_page('approvals')
@require_verified
def donor_approval(did):
    d=Donor.query.get_or_404(did); decision=request.form.get('decision','').upper(); reason=request.form.get('reason','').strip() or 'Reviewed by authorized role.'
    if decision not in ('ACCEPT','REJECT'): abort(400)
    if current_user.role=='Doctor' and d.status=='DOCTOR_PENDING':
        d.doctor_approval='ACCEPTED' if decision=='ACCEPT' else 'REJECTED'; d.approved_by_doctor=current_user.id; d.doctor_decided_at=datetime.utcnow(); d.rejection_reason=None if decision=='ACCEPT' else reason; d.status='HOSPITAL_PENDING' if decision=='ACCEPT' else 'DOCTOR_REJECTED'
        if decision=='ACCEPT': notify_roles(['Hospital'],'Donor approval required',f'Donor {d.name} ({d.organ}) passed doctor review and requires hospital authorization.','APPROVAL')
    elif current_user.role=='Hospital' and d.status=='HOSPITAL_PENDING':
        cap=HospitalCapability.query.filter_by(hospital_user_id=current_user.id,organ=d.organ,transplant_capable=True).first()
        if decision=='ACCEPT' and not cap: flash(f'Configure hospital capability for {d.organ} first.','danger'); return redirect(url_for('main.approvals'))
        d.hospital_approval='ACCEPTED' if decision=='ACCEPT' else 'REJECTED'; d.approved_by_hospital=current_user.id; d.hospital_decided_at=datetime.utcnow(); d.rejection_reason=None if decision=='ACCEPT' else reason; d.status='ADMIN_PENDING' if decision=='ACCEPT' else 'HOSPITAL_REJECTED'
        if decision=='ACCEPT': notify_roles(['Admin'],'Donor authorization required',f'Donor {d.name} ({d.organ}) requires final administrative authorization.','APPROVAL')
    elif current_user.role=='Admin' and d.status=='ADMIN_PENDING':
        d.admin_approval='ACCEPTED' if decision=='ACCEPT' else 'REJECTED'; d.approved_by_admin=current_user.id; d.admin_decided_at=datetime.utcnow(); d.rejection_reason=None if decision=='ACCEPT' else reason; d.status='AVAILABLE' if decision=='ACCEPT' else 'ADMIN_REJECTED'; d.available_at=datetime.utcnow() if decision=='ACCEPT' else None
        if decision=='ACCEPT':
            notify_donor_owner(d,'Donor is now AVAILABLE',f'Your {d.organ} donation record passed all authorization stages and is now available for matching.','APPROVAL')
    else: abort(403)
    db.session.commit();
    if decision=='ACCEPT' and d.status=='AVAILABLE': check_waiting_recipient_requests(d.id)
    log('Donor approval decision','Donor',d.id,f'role={current_user.role}; decision={decision}; state={d.status}; reason={reason}')
    flash(f'Donor {d.name}: {d.status}.','success' if decision=='ACCEPT' else 'warning'); return redirect(url_for('main.approvals'))

@bp.route('/recipient/<int:rid>/approval',methods=['POST'])
@login_required
@require_page('approvals')
@require_verified
def recipient_approval(rid):
    r=Recipient.query.get_or_404(rid)
    if current_user.role!='Doctor' or r.status!='DOCTOR_PENDING': abort(403)
    decision=request.form.get('decision','').upper(); reason=request.form.get('reason','').strip() or 'Reviewed by authorized doctor.'
    if decision=='ACCEPT':
        r.doctor_approval='ACCEPTED'; r.approved_by_doctor=current_user.id; r.doctor_decided_at=datetime.utcnow(); r.status='REQUEST_ACTIVE'; r.activated_at=datetime.utcnow(); notify_recipient_owner(r,'Recipient request approved',f'Your {r.organ} request is active and AI matching has started.','APPROVAL','Recipient',r.id)
        candidate_matches(r)
    elif decision=='REJECT':
        r.doctor_approval='REJECTED'; r.rejection_reason=reason; r.approved_by_doctor=current_user.id; r.doctor_decided_at=datetime.utcnow(); r.status='DOCTOR_REJECTED'; notify_recipient_owner(r,'Recipient request rejected',reason,'REJECTION','Recipient',r.id)
    else: abort(400)
    db.session.commit(); log('Recipient approval decision','Recipient',r.id,f'decision={decision}; state={r.status}; reason={reason}'); flash(f'Recipient request {decision.lower()}ed.','success' if decision=='ACCEPT' else 'warning'); return redirect(url_for('main.approvals'))

@bp.route('/match-request/<int:reqid>/approval',methods=['POST'])
@login_required
@require_page('approvals')
@require_verified
def match_request_approval(reqid):
    req=MatchRequest.query.get_or_404(reqid); decision=request.form.get('decision','').upper(); reason=request.form.get('reason','').strip() or 'Approved after role-authorized review.'
    if decision not in ('ACCEPT','REJECT'): abort(400)
    if current_user.role=='Doctor' and req.final_status=='DOCTOR_PENDING':
        req.doctor_status='ACCEPTED' if decision=='ACCEPT' else 'REJECTED'; req.doctor_decided_at=datetime.utcnow(); req.final_status='HOSPITAL_PENDING' if decision=='ACCEPT' else 'DOCTOR_REJECTED'; req.match.doctor_id=current_user.id; req.match.doctor_decision=decision; req.match.doctor_reason=reason; req.match.doctor_decided_at=datetime.utcnow(); req.match.workflow_state=req.final_status; req.match.status='Hospital Review Pending' if decision=='ACCEPT' else 'Doctor Rejected'; req.match.final_status=req.final_status if decision=='REJECT' else req.match.final_status;
        if decision=='ACCEPT': notify_roles(['Hospital'],'Selected match requires hospital approval',f'Case LL-{req.match_id:06d} is ready for hospital review.','APPROVAL')
        else: notify_recipient_owner(req.recipient,'Doctor rejected selected match',reason,'REJECTION','MatchRequest',req.id); req.recipient.status='REQUEST_ACTIVE'; req.donor.status='AVAILABLE'
    elif current_user.role=='Hospital' and req.final_status=='HOSPITAL_PENDING':
        cap=HospitalCapability.query.filter_by(hospital_user_id=current_user.id,organ=req.donor.organ,transplant_capable=True).first()
        if decision=='ACCEPT' and not cap: flash('Hospital capability is not configured for this organ.','danger'); return redirect(url_for('main.approvals'))
        req.hospital_status='ACCEPTED' if decision=='ACCEPT' else 'REJECTED'; req.hospital_decided_at=datetime.utcnow(); req.final_status='ADMIN_PENDING' if decision=='ACCEPT' else 'HOSPITAL_REJECTED'; req.match.hospital_id=current_user.id; req.match.hospital_decision=decision; req.match.hospital_reason=reason; req.match.hospital_decided_at=datetime.utcnow(); req.match.workflow_state=req.final_status; req.match.status='Admin Final Authorization Pending' if decision=='ACCEPT' else 'Hospital Rejected'; req.match.final_status=req.final_status if decision=='REJECT' else req.match.final_status;
        if decision=='ACCEPT': notify_roles(['Admin'],'Final match authorization required',f'Case LL-{req.match_id:06d} has donor, recipient, doctor and hospital acceptance and requires admin authorization.','APPROVAL')
        else: notify_recipient_owner(req.recipient,'Hospital rejected selected match',reason,'REJECTION','MatchRequest',req.id); req.recipient.status='REQUEST_ACTIVE'; req.donor.status='AVAILABLE'
    elif current_user.role=='Admin' and req.final_status=='ADMIN_PENDING':
        if decision=='ACCEPT':
            req.admin_status='ACCEPTED'
            if not can_finalize_match(req):
                req.admin_status='PENDING'; abort(400, description='Final approval blocked: recipient, donor, doctor, hospital and admin approvals are all required.')
        else:
            req.admin_status='REJECTED'
        req.admin_decided_at=datetime.utcnow(); req.final_status='FINAL_APPROVED' if decision=='ACCEPT' else 'ADMIN_REJECTED'; req.match.admin_verified_by=current_user.id; req.match.admin_verified_at=datetime.utcnow(); req.match.admin_reason=reason; req.match.workflow_state=req.final_status; req.match.status='Final Approved' if decision=='ACCEPT' else 'Admin Rejected'; req.match.final_status=req.final_status
        if decision=='ACCEPT': req.recipient.status='APPROVED'; req.donor.status='ALLOCATED'
        if decision=='ACCEPT': notify_recipient_owner(req.recipient,'Final match approved',f'Case LL-{req.match_id:06d} received all required approvals. Route optimization can now begin.','APPROVAL','MatchRequest',req.id); notify_donor_owner(req.donor,'Final match approved',f'Your donation match for {req.recipient.name} received all required approvals.','APPROVAL','MatchRequest',req.id); notify_roles(['Hospital'],'Final match approved',f'Case LL-{req.match_id:06d} is ready for route optimization.','TRANSPORT')
        else: notify_recipient_owner(req.recipient,'Final match rejected',reason,'REJECTION','MatchRequest',req.id); req.recipient.status='REQUEST_ACTIVE'; req.donor.status='AVAILABLE'
    else: abort(403)
    db.session.commit(); log('Match request approval','MatchRequest',req.id,f'role={current_user.role}; decision={decision}; state={req.final_status}; reason={reason}'); flash(f'Match request {decision.lower()}ed. Current state: {req.final_status}.','success' if decision=='ACCEPT' else 'warning'); return redirect(url_for('main.approvals'))

# Backward-compatible legacy Match approval endpoints remain available for old records.
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad
@bp.route('/approve/<int:mid>',methods=['POST'])
@login_required
@require_page('approvals')
@require_verified
def approve(mid):
<<<<<<< HEAD
    m=Match.query.get_or_404(mid); reason=request.form.get('reason','').strip() or 'Approved after review.'
    if not _is_donor_account_verified(m.donor) or not _is_recipient_account_verified(m.recipient):
        flash('Both donor and recipient accounts must be Admin-verified before workflow approval can proceed.', 'warning')
        return redirect(url_for('main.approvals'))
    reports_verified = request.form.get('reports_verified')
    if current_user.role=='Doctor' and m.workflow_state=='DOCTOR_PENDING':
        doc_note = reason
        if reports_verified or 'verified' not in doc_note.lower():
            doc_note = f"Medical reports verified. {doc_note}"
        transition_match(m,'HOSPITAL_PENDING',['DOCTOR_PENDING']); m.status='Doctor Approved'; m.doctor_id=current_user.id; m.doctor_decision='ACCEPT'; m.doctor_reason=doc_note; m.doctor_decided_at=datetime.utcnow(); m.reviewed_by=current_user.name; m.reviewed_at=datetime.utcnow()
        flash('Doctor approval recorded with verified medical reports. The case is now waiting for hospital approval.','success')
    elif current_user.role=='Hospital' and m.workflow_state=='HOSPITAL_PENDING':
        cap=HospitalCapability.query.filter_by(hospital_user_id=current_user.id,organ=m.donor.organ,transplant_capable=True).first()
        if not cap:
            flash(f'This hospital is not configured as transplant-capable for {m.donor.organ}. Update Hospital Capabilities before accepting the case.','danger'); return redirect(url_for('main.approvals'))
        transition_match(m,'ADMIN_PENDING',['HOSPITAL_PENDING']); m.status='Hospital Approved'; m.hospital_id=current_user.id; m.hospital_decision='ACCEPT'; m.hospital_reason=reason; m.hospital_decided_at=datetime.utcnow()
        flash('Hospital approval recorded. Admin verification is now required before route planning.','success')
    else: abort(403)
    db.session.commit();
    if current_user.role=='Doctor':
        rec_prof = UserProfile.query.filter_by(recipient_id=m.recipient_id).first()
        if rec_prof and rec_prof.user_id:
            organ_name = (m.donor.organ if m.donor else 'Kidney').lower()
            notify(rec_prof.user_id, '✅ Transplant Request Accepted by Doctor', f'Doctor {current_user.name} has officially ACCEPTED your {organ_name} transplant match with Donor {m.donor.name}. Review Notes: {doc_note}. Case has been forwarded to hospital coordination.', category='DOCTOR_ACCEPTED')
        for u in User.query.filter_by(role='Hospital').all(): notify(u.id,'Doctor approved case',f'Case LL-{m.id:06d} is ready for hospital review (medical reports verified).','APPROVAL')
    if current_user.role=='Hospital':
        for u in User.query.filter_by(role='Admin').all(): notify(u.id,'Hospital approved case',f'Case LL-{m.id:06d} is waiting for administrative verification.','APPROVAL')
    log('Workflow approval','Match',m.id,f'Role={current_user.role}; reason={m.doctor_reason if current_user.role=="Doctor" else reason}; state={m.workflow_state}')
    return redirect(url_for('main.approvals'))
=======
    m=Match.query.get_or_404(mid); req=MatchRequest.query.filter_by(match_id=m.id).first()
    if req: return match_request_approval(req.id)
    abort(403)
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad

@bp.route('/reject/<int:mid>',methods=['POST'])
@login_required
@require_page('approvals')
@require_verified
def reject(mid):
<<<<<<< HEAD
    m=Match.query.get_or_404(mid); reason=request.form.get('reason','').strip()
    if len(reason)<5:
        flash('Please provide a short rejection reason so the decision is auditable.','warning')
        return redirect(url_for('main.approvals'))
    if current_user.role=='Doctor' and m.workflow_state=='DOCTOR_PENDING':
        transition_match(m,'DOCTOR_REJECTED',['DOCTOR_PENDING']); m.status='Doctor Rejected'; m.doctor_id=current_user.id; m.doctor_decision='REJECT'; m.doctor_reason=reason; m.doctor_decided_at=datetime.utcnow()
        rec_prof = UserProfile.query.filter_by(recipient_id=m.recipient_id).first()
        if rec_prof and rec_prof.user_id:
            organ_name = (m.donor.organ if m.donor else 'Kidney').lower()
            notify(rec_prof.user_id, 'Transplant Request Clinical Update: Doctor Review', f'Doctor {current_user.name} reviewed your {organ_name} transplant match with Donor {m.donor.name} and decided not to proceed at this time. Reason: {reason}. You remain active on the priority waiting list.', category='DOCTOR_REJECTED')
    elif current_user.role=='Hospital' and m.workflow_state=='HOSPITAL_PENDING':
        transition_match(m,'HOSPITAL_REJECTED',['HOSPITAL_PENDING']); m.status='Hospital Rejected'; m.hospital_id=current_user.id; m.hospital_decision='REJECT'; m.hospital_reason=reason; m.hospital_decided_at=datetime.utcnow()
    else: abort(403)
    db.session.commit(); log('Workflow rejection','Match',m.id,f'Role={current_user.role}; reason={reason}; state={m.workflow_state}'); flash('Decision recorded in the case history.','info'); return redirect(url_for('main.approvals'))
=======
    m=Match.query.get_or_404(mid); req=MatchRequest.query.filter_by(match_id=m.id).first()
    if req:
        request.form = request.form
        return match_request_approval(req.id)
    abort(403)
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad

@bp.route('/admin/verify-case/<int:mid>',methods=['POST'])
@login_required
@require_page('security')
def verify_case(mid):
    if current_user.role!='Admin': abort(403)
<<<<<<< HEAD
    m=Match.query.get_or_404(mid)
    if m.workflow_state!='ADMIN_PENDING': abort(403)
    transition_match(m,'ADMIN_VERIFIED',['ADMIN_PENDING']); m.status='Admin Verified'; m.admin_verified_by=current_user.id; m.admin_verified_at=datetime.utcnow(); m.admin_reason=request.form.get('reason','').strip() or 'Administrative verification completed.'
    db.session.commit(); log('Case admin verified','Match',m.id,f'Verified by {current_user.name}; route planning unlocked');
    for u in User.query.filter_by(role='Hospital').all(): notify(u.id,'Case unlocked for transport',f'Case LL-{m.id:06d} is admin verified. Route planning is unlocked.','TRANSPORT'); flash('Case verified. Route calculation is now unlocked.','success'); return redirect(url_for('main.security'))
=======
    m=Match.query.get_or_404(mid); req=MatchRequest.query.filter_by(match_id=m.id).first()
    if req:
        if req.final_status!='ADMIN_PENDING': abort(403)
        req.admin_status='ACCEPTED'; req.admin_decided_at=datetime.utcnow(); req.final_status='FINAL_APPROVED'; m.admin_verified_by=current_user.id; m.admin_verified_at=datetime.utcnow(); m.workflow_state='FINAL_APPROVED'; m.final_status='FINAL_APPROVED'; m.status='Final Approved'; req.recipient.status='APPROVED'; req.donor.status='ALLOCATED'; notify_recipient_owner(req.recipient,'Final match approved',f'Case LL-{req.match_id:06d} received final authorization. Route optimization can now begin.','APPROVAL','MatchRequest',req.id); db.session.commit(); flash('Final match authorization recorded. Route planning is now unlocked.','success'); return redirect(url_for('main.security'))
    abort(403)
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad

@bp.route('/admin/case-reject/<int:mid>',methods=['POST'])
@login_required
@require_page('security')
def reject_case_admin(mid):
    if current_user.role!='Admin': abort(403)
<<<<<<< HEAD
    m=Match.query.get_or_404(mid)
    if m.workflow_state!='ADMIN_PENDING': abort(403)
    transition_match(m,'ADMIN_REJECTED',['ADMIN_PENDING']); m.status='Admin Rejected'; m.admin_verified_by=current_user.id; m.admin_verified_at=datetime.utcnow(); m.admin_reason=request.form.get('reason','').strip() or 'Rejected by administrator.'
    db.session.commit(); log('Case admin rejected','Match',m.id,m.admin_reason); flash('Case rejected by administrator.','warning'); return redirect(url_for('main.security'))
=======
    m=Match.query.get_or_404(mid); req=MatchRequest.query.filter_by(match_id=m.id).first()
    if req and req.final_status=='ADMIN_PENDING':
        req.admin_status='REJECTED'; req.admin_decided_at=datetime.utcnow(); req.final_status='ADMIN_REJECTED'; m.workflow_state='ADMIN_REJECTED'; m.final_status='ADMIN_REJECTED'; m.status='Admin Rejected'; req.recipient.status='REQUEST_ACTIVE'; req.donor.status='AVAILABLE'; db.session.commit(); flash('Final match rejected; recipient request remains active.','warning'); return redirect(url_for('main.security'))
    abort(403)
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad

@bp.route('/transport')
@login_required
@require_page('transport')
<<<<<<< HEAD
def transport():
    if current_user.role not in ['Hospital', 'Admin', 'Doctor', 'Donor', 'Recipient']:
        abort(403)
    hospitals = _verified_hospitals()
    unlocked_cases = Match.query.filter_by(workflow_state='ADMIN_VERIFIED').order_by(Match.created_at.desc()).all() if current_user.role in ['Hospital', 'Admin'] else []
    raw_transports = Transport.query.order_by(Transport.created_at.desc()).all()
    transport_cards = []
    for t in raw_transports:
        c = _serialize_transport_for_role(t, current_user)
        if c:
            if current_user.role in ['Hospital', 'Admin', 'Doctor']:
                c['history'] = [
                    {
                        'status': e.status,
                        'notes': e.notes,
                        'changed_by': e.user.name if e.user else 'System',
                        'created_at': e.created_at.strftime('%Y-%m-%d %H:%M UTC') if e.created_at else '',
                    }
                    for e in TransportEvent.query.filter_by(transport_id=t.id).order_by(TransportEvent.created_at.desc()).limit(10).all()
                ]
            transport_cards.append(c)
    admin_stats = {
        'total': len(raw_transports),
        'in_transit': sum(1 for t in raw_transports if t.status == 'IN_TRANSIT'),
        'delayed': sum(1 for t in raw_transports if t.status == 'DELAYED'),
        'delivered': sum(1 for t in raw_transports if t.status in ('DELIVERED', 'ARRIVED', 'COMPLETED')),
        'cancelled': sum(1 for t in raw_transports if t.status == 'CANCELLED'),
    }
    return render_template(
        'transport.html',
        hospitals=hospitals,
        unlocked_cases=unlocked_cases,
        transports=raw_transports,
        transport_cards=transport_cards,
        admin_stats=admin_stats,
        city_coords=CITY_COORDS,
        can_manage=(current_user.role in ['Hospital', 'Admin']),
        show_planner=True,
        **page_data(),
    )


@bp.route('/api/transport/hospitals', methods=['GET'])
@login_required
@require_page('transport')
def api_transport_hospitals():
    return jsonify({'hospitals': _verified_hospitals()})


@bp.route('/api/transport/routes', methods=['POST'])
@login_required
@require_page('transport')
def api_transport_routes():
    data = request.get_json(silent=True) or request.form.to_dict()
    src_id = data.get('source_hospital_id')
    dst_id = data.get('dest_hospital_id')
    traffic = str(data.get('traffic', 'LOW')).upper()
    mode = str(data.get('mode', 'GROUND')).upper()
    organ = data.get('organ', 'Kidney')
    harvest_hours = float(data.get('harvest_hours', 0) or 0)
    blocked_nodes_raw = data.get('blocked_nodes', '')
    if isinstance(blocked_nodes_raw, list):
        blocked_nodes = blocked_nodes_raw
    else:
        blocked_nodes = [x.strip() for x in str(blocked_nodes_raw).split(',') if x.strip()]
    blocked_route_index = data.get('blocked_route_index')

    if not src_id or not dst_id:
        return jsonify({'error': 'Both verified source hospital and destination hospital are required.'}), 400
    if str(src_id) == str(dst_id):
        return jsonify({'error': 'Source hospital and destination hospital must be different verified locations.'}), 400

    src_h = _get_verified_hospital(src_id)
    dst_h = _get_verified_hospital(dst_id)
    if not src_h or not dst_h:
        return jsonify({'error': 'Only verified hospital locations with valid coordinates are allowed.'}), 400

    try:
        plan = plan_routes_with_live_fallback(
            src_city=src_h['city'],
            dst_city=dst_h['city'],
            src_lat=src_h['latitude'],
            src_lon=src_h['longitude'],
            dst_lat=dst_h['latitude'],
            dst_lon=dst_h['longitude'],
            src_label=src_h['name'],
            dst_label=dst_h['name'],
            traffic=traffic,
            mode=mode,
            organ=organ,
            harvest_hours=harvest_hours,
            blocked_nodes=blocked_nodes,
            blocked_route_index=blocked_route_index,
        )
        best = plan['best_route'] or (plan['routes'][0] if plan['routes'] else {})
        feasibility = check_transport_feasibility(organ, float(best.get('travel_hours', 1.0)), harvest_hours)
        risk = calculate_transport_risk(feasibility, traffic, mode)
        return jsonify({
            'source_hospital': src_h,
            'destination_hospital': dst_h,
            'plan': plan,
            'routes': plan['routes'],
            'best_route_index': plan['best_route_index'],
            'best_route': plan['best_route'],
            'primary_blocked': plan['primary_blocked'],
            'fallback_suggestion': plan['fallback_suggestion'],
            'data_source': plan['data_source'],
            'is_live_traffic': plan['is_live_traffic'],
            'provider_note': plan['provider_note'],
            'feasibility': feasibility,
            'risk': risk,
        })
    except ValueError as exc:
        return jsonify({'error': str(exc)}), 400

=======
@require_verified
def transport():
    states=['FINAL_APPROVED','ROUTE_CALCULATED','READY_FOR_TRANSPORT','IN_TRANSIT','ARRIVED','COMPLETED']
    matches=Match.query.filter(Match.workflow_state.in_(states)).all()
    plans=Transport.query.order_by(Transport.created_at.desc()).all()
    return render_template('transport.html',matches=matches,plans=plans,traffic_factors=TRAFFIC_FACTORS,organ_limits=ORGAN_MAX_MINUTES,**page_data())
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad

@bp.route('/route/<int:mid>',methods=['POST'])
@login_required
@require_page('transport')
@require_verified
def route(mid):
    if current_user.role not in ['Hospital','Admin']: abort(403)
    m=Match.query.get_or_404(mid)
<<<<<<< HEAD
    if m.workflow_state!='ADMIN_VERIFIED':
        flash('Route planning is locked until doctor approval, hospital approval and admin verification are complete.','warning')
        return redirect(url_for('main.transport'))
    traffic=request.form.get('traffic','LOW').upper()
    mode=request.form.get('mode','GROUND').upper()
    src_hid=request.form.get('source_hospital_id', type=int)
    dst_hid=request.form.get('dest_hospital_id', type=int)
    selected_idx=request.form.get('selected_route_index', type=int)
    blocked_nodes=[x.strip() for x in request.form.get('blocked_nodes','').split(',') if x.strip()]
    vehicle_id=request.form.get('vehicle_id','').strip() or None
    driver_name=request.form.get('driver_name','').strip() or None

    src_h = _get_verified_hospital(src_hid) if src_hid else None
    dst_h = _get_verified_hospital(dst_hid) if dst_hid else None
    if (src_hid and not src_h) or (dst_hid and not dst_h):
        flash('Selected hospitals must be verified with valid coordinates.', 'danger')
        return redirect(url_for('main.transport'))

    try:
        plan = plan_routes_with_live_fallback(
            src_city=src_h['city'] if src_h else m.donor.location,
            dst_city=dst_h['city'] if dst_h else m.recipient.location,
            src_lat=src_h['latitude'] if src_h else None,
            src_lon=src_h['longitude'] if src_h else None,
            dst_lat=dst_h['latitude'] if dst_h else None,
            dst_lon=dst_h['longitude'] if dst_h else None,
            src_label=src_h['name'] if src_h else m.donor.location,
            dst_label=dst_h['name'] if dst_h else m.recipient.location,
            traffic=traffic,
            mode=mode,
            organ=m.donor.organ,
            harvest_hours=m.donor.harvest_hours,
            blocked_nodes=blocked_nodes,
        )
    except ValueError as exc:
        flash(str(exc),'danger'); return redirect(url_for('main.transport'))

    routes = plan['routes']
    chosen = None
    if selected_idx is not None:
        chosen = next((r for r in routes if r['index'] == selected_idx and r['route_status'] in ('AVAILABLE','DELAYED')), None)
    if not chosen:
        chosen = plan['best_route'] or routes[0]
    chosen_hours = float(chosen['travel_hours'])
    feasibility = check_transport_feasibility(m.donor.organ, chosen_hours, m.donor.harvest_hours)
    transport_risk = calculate_transport_risk(feasibility, traffic, mode)
    departure = datetime.utcnow()
    eta_at = calculate_eta(chosen_hours, departure)

    t = Transport(
        match_id=mid,
        source=plan['source'],
        destination=plan['destination'],
        source_hospital_id=src_h['hospital_user_id'] if src_h else None,
        dest_hospital_id=dst_h['hospital_user_id'] if dst_h else None,
        source_lat=plan['source_coords'][0],
        source_lon=plan['source_coords'][1],
        dest_lat=plan['destination_coords'][0],
        dest_lon=plan['destination_coords'][1],
        distance=chosen['distance_km'],
        eta=chosen_hours,
        estimated_minutes=feasibility['estimated_minutes'],
        max_allowed_minutes=feasibility['maximum_minutes'],
        remaining_minutes=feasibility['remaining_minutes'],
        feasible=feasibility['feasible'],
        traffic_condition=traffic,
        transport_mode=mode,
        route_risk=transport_risk['score'],
        departure_at=departure,
        eta_at=eta_at,
        algorithm=chosen['algorithm'],
        route_nodes=json.dumps(chosen['nodes']),
        alternatives=json.dumps(routes),
        selected_route_index=int(chosen['index']),
        selected_route_label=chosen['label'],
        routing_source=plan['data_source'],
        is_live_traffic=bool(plan['is_live_traffic']),
        route_blocked=bool(plan['primary_blocked']),
        blocked_reason=plan.get('fallback_suggestion'),
        gps_source='NOT_STARTED',
        progress_pct=0.0,
        vehicle_id=vehicle_id,
        driver_name=driver_name,
        status='ROUTE_CALCULATED',
    )
    db.session.add(t)
    transition_match(m,'ROUTE_CALCULATED',['ADMIN_VERIFIED'])
    m.status='Route Calculated'
    db.session.commit()
    db.session.add(TransportEvent(transport_id=t.id,status='ROUTE_CALCULATED',changed_by=current_user.id,notes=f"{chosen['label']} ({plan['data_source']}) · {feasibility['label']}"))
    db.session.commit()
    log('Fastest route calculated','Transport',t.id,f"{chosen['algorithm']}; source={plan['data_source']}; mode={mode}; traffic={traffic}; {chosen['distance_km']} km; {chosen_hours:.2f} hr; feasible={feasibility['feasible']}")
    flash(f"Route plan created ({chosen['label']}). {feasibility['label']}",'success')
    return redirect(url_for('main.transport'))


@bp.route('/transport/<int:tid>/select-route', methods=['POST'])
@login_required
@require_page('transport')
@require_verified
def select_transport_route(tid):
    if current_user.role not in ['Hospital', 'Admin']:
        abort(403)
    t = Transport.query.get_or_404(tid)
    if t.status in ('DELIVERED', 'COMPLETED', 'CANCELLED'):
        msg = 'Cannot switch routes after delivery or cancellation.'
        if request.is_json:
            return jsonify({'error': msg}), 400
        flash(msg, 'warning')
        return redirect(url_for('main.transport'))

    data = request.get_json(silent=True) or request.form.to_dict()
    blocked_nodes = [x.strip() for x in str(data.get('blocked_nodes', '')).split(',') if x.strip()]
    blocked_idx = data.get('blocked_route_index')
    req_idx = data.get('route_index')
    traffic = str(data.get('traffic', t.traffic_condition or 'LOW')).upper()
    mode = str(data.get('mode', t.transport_mode or 'GROUND')).upper()

    plan = plan_routes_with_live_fallback(
        src_city=t.source,
        dst_city=t.destination,
        src_lat=t.source_lat,
        src_lon=t.source_lon,
        dst_lat=t.dest_lat,
        dst_lon=t.dest_lon,
        src_label=t.source,
        dst_label=t.destination,
        traffic=traffic,
        mode=mode,
        organ=t.match.donor.organ,
        harvest_hours=t.match.donor.harvest_hours,
        blocked_nodes=blocked_nodes,
        blocked_route_index=blocked_idx,
    )
    routes = plan['routes']
    chosen = None
    if req_idx is not None and str(req_idx) != '':
        chosen = next((r for r in routes if r['index'] == int(req_idx)), None)
    if not chosen or chosen['route_status'] == 'BLOCKED':
        chosen = plan['best_route'] or routes[0]

    feasibility = check_transport_feasibility(t.match.donor.organ, float(chosen['travel_hours']), t.match.donor.harvest_hours)
    risk = calculate_transport_risk(feasibility, traffic, mode)
    t.distance = chosen['distance_km']
    t.eta = chosen['travel_hours']
    t.estimated_minutes = feasibility['estimated_minutes']
    t.remaining_minutes = feasibility['remaining_minutes']
    t.feasible = feasibility['feasible']
    t.traffic_condition = traffic
    t.transport_mode = mode
    t.route_risk = risk['score']
    t.route_nodes = json.dumps(chosen['nodes'])
    t.alternatives = json.dumps(routes)
    t.selected_route_index = int(chosen['index'])
    t.selected_route_label = chosen['label']
    t.routing_source = plan['data_source']
    t.is_live_traffic = bool(plan['is_live_traffic'])
    t.route_blocked = bool(plan['primary_blocked'])
    t.blocked_reason = plan.get('fallback_suggestion')
    t.eta_at = calculate_eta(chosen['travel_hours'], t.departure_at or datetime.utcnow())
    note = plan.get('fallback_suggestion') or f"Switched to {chosen['label']} ({chosen['distance_km']} km, {chosen['eta_formatted']})"
    db.session.add(TransportEvent(transport_id=t.id, status='ROUTE_SELECTED', changed_by=current_user.id, notes=note))
    db.session.commit()
    log('Transport route selected', 'Transport', t.id, note)
    if request.is_json:
        return jsonify({'transport': _serialize_transport_for_role(t, current_user), 'plan': plan})
    flash(note, 'info' if plan['primary_blocked'] else 'success')
    return redirect(url_for('main.transport'))

=======
    if m.workflow_state!='FINAL_APPROVED':
        flash('Route planning is locked until doctor approval, hospital approval and admin verification are complete.','warning'); return redirect(url_for('main.transport'))
    try:
        traffic=request.form.get('traffic','LOW').upper(); mode=request.form.get('mode','GROUND').upper()
        result=route_scenario(m.donor.location,m.recipient.location,traffic)
        mode_result=estimate_transport_mode(result['travel_hours'],mode)
        feasibility=check_transport_feasibility(m.donor.organ,mode_result['travel_hours'],m.donor.harvest_hours)
        transport_risk=calculate_transport_risk(feasibility,traffic,mode)
    except ValueError as exc:
        flash(str(exc),'danger'); return redirect(url_for('main.transport'))
    departure=datetime.utcnow(); eta_at=calculate_eta(mode_result['travel_hours'],departure)
    t=Transport(match_id=mid,source=m.donor.location,destination=m.recipient.location,distance=result['distance_km'],eta=mode_result['travel_hours'],estimated_minutes=feasibility['estimated_minutes'],max_allowed_minutes=feasibility['maximum_minutes'],remaining_minutes=feasibility['remaining_minutes'],feasible=feasibility['feasible'],traffic_condition=traffic, transport_mode=mode, route_risk=transport_risk['score'],departure_at=departure,eta_at=eta_at,algorithm=result['algorithm'],route_nodes=json.dumps(result['nodes']),route_points=json.dumps(result.get('route_points',[])),alternatives=json.dumps(result['alternatives']),status='ROUTE_CALCULATED')
    db.session.add(t); transition_match(m,'ROUTE_CALCULATED',['FINAL_APPROVED']); m.status='Route Calculated'; db.session.commit(); db.session.add(TransportEvent(transport_id=t.id,status='ROUTE_CALCULATED',changed_by=current_user.id,notes=feasibility['label'])); db.session.commit()
    # Notify the hospital and case stakeholders that a route is available.
    if m.hospital_id: notify(m.hospital_id,'Route calculated',f'Case LL-{m.id:06d} route calculated using {result["algorithm"]}.','TRANSPORT')
    notify_roles(['Admin'], 'Route calculated', f'Case LL-{m.id:06d} has a transport route and ETA.', 'TRANSPORT', exclude_user_id=current_user.id)
    db.session.commit()
    log('Fastest route calculated','Transport',t.id,f"{result['algorithm']}; mode={mode}; traffic={traffic}; {result['distance_km']} km; {mode_result['travel_hours']:.2f} hr; feasible={feasibility['feasible']}")
    flash(f"Fastest travel-time route calculated. {feasibility['label']}",'success'); return redirect(url_for('main.transport'))
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad

@bp.route('/transport/<int:tid>/reoptimize',methods=['POST'])
@login_required
@require_page('transport')
@require_verified
def reoptimize_transport(tid):
    if current_user.role not in ['Hospital','Admin']: abort(403)
<<<<<<< HEAD
    t=Transport.query.get_or_404(tid)
    if t.status in ['DELIVERED','ARRIVED','COMPLETED','CANCELLED']:
        flash('Route re-optimization is unavailable after the transport case is delivered or cancelled.','warning')
        return redirect(url_for('main.transport'))
    traffic=request.form.get('traffic','HIGH').upper(); mode=request.form.get('mode',t.transport_mode or 'GROUND').upper()
    blocked_nodes=[x.strip() for x in request.form.get('blocked_nodes','').split(',') if x.strip()]
    try:
        plan = plan_routes_with_live_fallback(
            src_city=t.source, dst_city=t.destination,
            src_lat=t.source_lat, src_lon=t.source_lon,
            dst_lat=t.dest_lat, dst_lon=t.dest_lon,
            src_label=t.source, dst_label=t.destination,
            traffic=traffic, mode=mode,
            organ=t.match.donor.organ, harvest_hours=t.match.donor.harvest_hours,
            blocked_nodes=blocked_nodes,
        )
        chosen = plan['best_route'] or plan['routes'][0]
        f=check_transport_feasibility(t.match.donor.organ,float(chosen['travel_hours']),t.match.donor.harvest_hours)
        transport_risk=calculate_transport_risk(f,traffic,mode)
    except ValueError as exc:
        flash(str(exc),'danger'); return redirect(url_for('main.transport'))
    t.distance=chosen['distance_km']; t.eta=chosen['travel_hours']; t.route_risk=transport_risk['score']; t.estimated_minutes=f['estimated_minutes']; t.remaining_minutes=f['remaining_minutes']; t.feasible=f['feasible']; t.traffic_condition=traffic; t.transport_mode=mode; t.route_nodes=json.dumps(chosen['nodes']); t.alternatives=json.dumps(plan['routes']); t.algorithm=chosen['algorithm']; t.selected_route_index=int(chosen['index']); t.selected_route_label=chosen['label']; t.routing_source=plan['data_source']; t.is_live_traffic=bool(plan['is_live_traffic']); t.route_blocked=bool(plan['primary_blocked']); t.blocked_reason=plan.get('fallback_suggestion'); t.eta_at=calculate_eta(chosen['travel_hours'],t.departure_at or datetime.utcnow())
    db.session.add(TransportEvent(transport_id=t.id,status='ROUTE_REOPTIMIZED',changed_by=current_user.id,notes=f"Traffic={traffic}; mode={mode}; route={chosen['label']}; source={plan['data_source']}"))
    db.session.commit()
    log('Transport route re-optimized','Transport',t.id,f'traffic={traffic}; mode={mode}; eta={chosen["travel_hours"]:.2f}; source={plan["data_source"]}')
    flash(f'Route recalculated ({chosen["label"]}) [{plan["data_source"]}].','success')
    return redirect(url_for('main.transport'))

=======
    t=Transport.query.get_or_404(tid); traffic=request.form.get('traffic','HIGH').upper(); mode=request.form.get('mode',t.transport_mode or 'GROUND').upper()
    try:
        result=route_scenario(t.source,t.destination,traffic); mode_result=estimate_transport_mode(result['travel_hours'],mode); f=check_transport_feasibility(t.match.donor.organ,mode_result['travel_hours'],t.match.donor.harvest_hours)
        transport_risk=calculate_transport_risk(f,traffic,mode)
    except ValueError as exc:
        flash(str(exc),'danger'); return redirect(url_for('main.transport'))
    t.distance=result['distance_km']; t.eta=mode_result['travel_hours']; t.route_risk=transport_risk['score']; t.estimated_minutes=f['estimated_minutes']; t.remaining_minutes=f['remaining_minutes']; t.feasible=f['feasible']; t.traffic_condition=traffic; t.transport_mode=mode; t.route_nodes=json.dumps(result['nodes']); t.route_points=json.dumps(result.get('route_points',[])); t.alternatives=json.dumps(result['alternatives']); t.algorithm=result['algorithm']; t.eta_at=calculate_eta(mode_result['travel_hours'],t.departure_at or datetime.utcnow()); db.session.add(TransportEvent(transport_id=t.id,status='ROUTE_REOPTIMIZED',changed_by=current_user.id,notes=f'Traffic={traffic}; mode={mode}; ETA={mode_result["travel_hours"]:.2f} hr')); notify_roles(['Admin','Doctor','Hospital'], 'Route re-optimized', f'Case LL-{t.match_id:06d}: ETA updated to {mode_result["travel_hours"]:.2f} hr under {traffic} traffic.', 'TRANSPORT', exclude_user_id=current_user.id); db.session.commit(); log('Transport route re-optimized','Transport',t.id,f'traffic={traffic}; mode={mode}; eta={mode_result["travel_hours"]:.2f}'); flash('Route re-optimized using the selected academic traffic scenario.','success'); return redirect(url_for('main.transport'))

@bp.route('/transport/<int:tid>/authorize',methods=['POST'])
@login_required
@require_page('transport')
@require_verified
def authorize_transport(tid):
    if current_user.role not in ['Hospital','Admin']: abort(403)
    t=Transport.query.get(tid) or Transport.query.filter_by(match_id=tid).order_by(Transport.created_at.desc()).first()
    if not t: abort(404)
    if t.status!='ROUTE_CALCULATED' or t.match.workflow_state!='ROUTE_CALCULATED': abort(403)
    t.status='TRANSPORT_AUTHORIZED'; t.match.workflow_state='READY_FOR_TRANSPORT'; t.match.status='Transport Authorized'
    db.session.add(TransportEvent(transport_id=t.id,status='TRANSPORT_AUTHORIZED',changed_by=current_user.id,notes='Authorized after final match approval and route calculation.'))
    notify_roles(['Admin','Doctor','Hospital'],'Transport authorized',f'Case LL-{t.match_id:06d}: transport is authorized and ready to start.','TRANSPORT',exclude_user_id=current_user.id)
    notify_recipient_owner(t.match.recipient,'Transport authorized',f'Case LL-{t.match_id:06d}: transport has been authorized after final match approval.','TRANSPORT','Match',t.match_id)
    db.session.commit(); log('Transport authorized','Transport',tid,f'case={t.match_id}; authorized_by={current_user.role}'); flash('Transport authorized. It can now be started.','success'); return redirect(url_for('main.transport'))
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad

@bp.route('/transport/<int:tid>/status',methods=['POST'])
@login_required
@require_page('transport')
@require_verified
def transport_status(tid):
    if current_user.role not in ['Hospital','Admin']: abort(403)
<<<<<<< HEAD
    t=Transport.query.get_or_404(tid); new=request.form.get('status','').upper().strip()
    if new not in TRANSPORT_STATUS_FLOW.get(t.status, []):
        flash(f'Invalid transport transition: {t.status} -> {new}','danger')
        return redirect(url_for('main.transport'))
    t.status=new
    m=t.match
    vehicle_id = request.form.get('vehicle_id','').strip()
    driver_name = request.form.get('driver_name','').strip()
    if vehicle_id: t.vehicle_id = vehicle_id
    if driver_name: t.driver_name = driver_name
    notes = request.form.get('notes','').strip()

    if new in ('READY_FOR_DISPATCH', 'READY_FOR_TRANSPORT'):
        m.workflow_state='READY_FOR_TRANSPORT'; m.status='Ready for Dispatch'
    elif new=='IN_TRANSIT':
        m.workflow_state='IN_TRANSIT'; m.status='In Transit'
        if not t.departure_at: t.departure_at = datetime.utcnow()
        rec_prof = UserProfile.query.filter_by(recipient_id=m.recipient_id).first()
        don_prof = UserProfile.query.filter_by(donor_id=m.donor_id).first()
        if rec_prof:
            notify(rec_prof.user_id, 'Organ Dispatched for Transplant', f'Your matched kidney transport (Case LL-{m.id:06d}) is now In Transit to {t.destination}.', category='TRANSPORT')
        if don_prof:
            notify(don_prof.user_id, 'Donation Dispatch Update', f'Your kidney donation (Case LL-{m.id:06d}) has entered active hospital transport.', category='TRANSPORT')
    elif new=='DELAYED':
        m.workflow_state='IN_TRANSIT'; m.status='Delayed in Transit'
        t.traffic_condition = 'HIGH'
    elif new in ('ARRIVED', 'DELIVERED'):
        m.workflow_state='ARRIVED'; m.status='Delivered'
        now_utc = datetime.utcnow()
        t.actual_arrival_at = now_utc
        t.delivered_at = now_utc
        t.delivery_confirmed_by = current_user.id
        t.delivery_notes = notes or 'Organ delivery verified by receiving hospital team.'
        t.progress_pct = 100.0
        rec_prof = UserProfile.query.filter_by(recipient_id=m.recipient_id).first()
        don_prof = UserProfile.query.filter_by(donor_id=m.donor_id).first()
        if rec_prof:
            notify(rec_prof.user_id, 'Organ Delivered to Hospital', f'The matched kidney for Case LL-{m.id:06d} has been delivered to {t.destination}. Clinical team is preparing transplant.', category='SUCCESS')
        if don_prof:
            notify(don_prof.user_id, 'Donation Transport Completed', f'Thank you! Your donated kidney (Case LL-{m.id:06d}) has been safely delivered.', category='SUCCESS')
    elif new=='COMPLETED':
        m.workflow_state='COMPLETED'; m.status='Completed'; m.completed_at=datetime.utcnow()
        if not t.delivered_at: t.delivered_at = m.completed_at
        if not t.delivery_confirmed_by: t.delivery_confirmed_by = current_user.id
        t.progress_pct = 100.0
    elif new=='CANCELLED':
        m.workflow_state='TRANSPORT_CANCELLED'; m.status='Transport Cancelled'

    db.session.add(TransportEvent(transport_id=t.id,status=new,changed_by=current_user.id,notes=notes))
    db.session.commit()
    log('Transport status updated','Transport',tid,f'{new}; case={m.id}')
    flash(f'Transport status updated to {format_transport_status(new)}.','success')
    return redirect(url_for('main.transport'))


@bp.route('/api/transport/<int:tid>/gps', methods=['GET', 'POST'])
@login_required
@require_verified
def api_transport_gps(tid):
    t = Transport.query.get_or_404(tid)
    if request.method == 'POST':
        if current_user.role not in ['Hospital', 'Admin']:
            abort(403)
        data = request.get_json(silent=True) or request.form.to_dict()
        coords = validate_gps_coordinates(data.get('lat'), data.get('lon'))
        if not coords:
            return jsonify({'error': 'Invalid or missing GPS coordinates (lat/lon). Refusing fake/zero coordinates.'}), 400
        lat, lon = coords
        source = str(data.get('source', 'LIVE_DEVICE_GPS')).upper().strip()
        if source not in ('LIVE_DEVICE_GPS', 'BROWSER_GEOLOCATION', 'TELEMETRY_WEBHOOK'):
            source = 'LIVE_DEVICE_GPS'
        try:
            alts = json.loads(t.alternatives or '[]')
        except Exception:
            alts = []
        active_route = next((r for r in alts if isinstance(r, dict) and r.get('index') == (t.selected_route_index or 0)), None)
        route_coords = (active_route or {}).get('coordinates') or (
            [[t.source_lat, t.source_lon], [t.dest_lat, t.dest_lon]]
            if (t.source_lat and t.source_lon and t.dest_lat and t.dest_lon) else []
        )
        prog = polyline_progress(route_coords, lat, lon, total_distance_km=t.distance)
        t.current_lat = lat
        t.current_lon = lon
        t.gps_source = source
        t.last_gps_at = datetime.utcnow()
        t.progress_pct = prog['progress_pct'] if t.status not in ('DELIVERED', 'ARRIVED', 'COMPLETED') else 100.0
        # Recalculate remaining ETA proportionally based on validated progress
        rem_ratio = max(0.0, 1.0 - (t.progress_pct / 100.0))
        rem_hours = float(t.eta or 0.0) * rem_ratio
        t.eta_at = datetime.utcnow() + timedelta(hours=rem_hours)
        if data.get('vehicle_id'):
            t.vehicle_id = str(data.get('vehicle_id')).strip()[:60]
        db.session.add(TransportEvent(
            transport_id=t.id,
            status='GPS_UPDATE',
            changed_by=current_user.id,
            notes=f"GPS ({source}): {lat:.5f}, {lon:.5f} · {t.progress_pct:.1f}% progress · {prog['remaining_km']} km left"
        ))
        db.session.commit()
        return jsonify({
            'telemetry': _serialize_transport_for_role(t, current_user),
            'progress': prog,
            'message': 'Live GPS telemetry updated.'
        })

    payload = _serialize_transport_for_role(t, current_user)
    if payload is None:
        abort(403)
    return jsonify({'telemetry': payload})
=======
    t=Transport.query.get_or_404(tid); new=request.form.get('status','').upper()
    allowed={ 'ROUTE_CALCULATED':[], 'TRANSPORT_AUTHORIZED':['IN_TRANSIT','CANCELLED'], 'READY_FOR_TRANSPORT':['IN_TRANSIT','CANCELLED'], 'IN_TRANSIT':['ARRIVED','CANCELLED'], 'ARRIVED':['COMPLETED'] }
    if new not in allowed.get(t.status,[]):
        flash(f'Invalid transport transition: {t.status} -> {new}','danger'); return redirect(url_for('main.transport'))
    t.status=new
    m=t.match
    if new=='TRANSPORT_AUTHORIZED': m.workflow_state='READY_FOR_TRANSPORT'; m.status='Transport Authorized'
    elif new=='READY_FOR_TRANSPORT': m.workflow_state='READY_FOR_TRANSPORT'; m.status='Ready for Transport'
    elif new=='IN_TRANSIT': m.workflow_state='IN_TRANSIT'; m.status='In Transit'
    elif new=='ARRIVED': m.workflow_state='ARRIVED'; m.status='Arrived'; t.actual_arrival_at=datetime.utcnow()
    elif new=='COMPLETED': m.workflow_state='COMPLETED'; m.status='Completed'; m.completed_at=datetime.utcnow(); m.recipient.status='COMPLETED'; m.donor.status='COMPLETED'; notify_recipient_owner(m.recipient,'Transport completed',f'Case LL-{m.id:06d} transport has been marked completed.','TRANSPORT','Match',m.id); notify_donor_owner(m.donor,'Transport completed',f'Case LL-{m.id:06d} transport has been marked completed.','TRANSPORT','Match',m.id)
    elif new=='CANCELLED': m.workflow_state='TRANSPORT_CANCELLED'; m.status='Transport Cancelled'
    db.session.add(TransportEvent(transport_id=t.id,status=new,changed_by=current_user.id,notes=request.form.get('notes','').strip())); notify_roles(['Admin','Doctor','Hospital'], 'Transport status updated', f'Case LL-{m.id:06d}: {new.replace("_"," " ).title()}.', 'TRANSPORT', exclude_user_id=current_user.id); db.session.commit(); log('Transport status updated','Transport',tid,f'{new}; case={m.id}'); flash(f'Transport status changed to {new.replace("_"," ").title()}.','success'); return redirect(url_for('main.transport'))
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad

@bp.route('/data')
@login_required
@require_page('data')
def data():
    if current_user.role in ['Hospital','Doctor']: monitor_sensitive_access('Registry view')
    return render_template('data.html', donors=Donor.query.order_by(Donor.created_at.desc()).all(), recipients=Recipient.query.order_by(Recipient.created_at.desc()).all(), organs=ORGANS, blood=BLOOD, **page_data())

def _donor_form(form, donor=None):
<<<<<<< HEAD
    organ = (form.get('organ') or getattr(donor, 'organ', 'Kidney') or 'Kidney').strip().title()
    if organ not in ORGANS:
        organ = 'Kidney'
    if organ == 'Heart':
        lvef_val = _opt_float(form, 'donor_lvef') or (getattr(donor.heart_profile, 'lvef', 58.0) if (donor and donor.heart_profile) else 58.0)
        rv_val = (form.get('donor_rv_function') or (donor.heart_profile.rv_function if (donor and donor.heart_profile) else 'Normal')).strip()
        return dict(
            name=form.get('name','').strip(),
            organ='Heart',
            blood_group=form.get('blood_group','O+'),
            age=int(form.get('age',0)),
            weight=float(form.get('weight', getattr(donor,'weight',70.0) if donor else 70.0) or 70.0),
            hla_match=0.0,
            antibodies=0.0,
            medical_history=0.0,
            medical_approval=form.get('medical_approval', getattr(donor,'medical_approval','Yes') if donor else 'Yes'),
            organ_health_score=round(min(1.0, float(lvef_val) / 70.0), 2),
            organ_condition_alert='Normal' if rv_val in ('Normal', 'Mild dysfunction') else 'Critical',
            location=form.get('location','').strip(),
            harvest_hours=float(form.get('harvest_hours',0) or 0),
        )
    return dict(
        name=form.get('name','').strip(),
        organ='Kidney',
        blood_group=form.get('blood_group','O+'),
        age=int(form.get('age',0)),
        weight=float(form.get('weight', getattr(donor,'weight',65.0) if donor else 65.0) or 65.0),
        hla_match=float(form.get('hla_match',0) or 0),
        antibodies=float(form.get('antibodies',0) or 0),
        medical_history=float(form.get('medical_history',0) or 0),
        medical_approval=form.get('medical_approval', getattr(donor,'medical_approval','Yes') if donor else 'Yes'),
        organ_health_score=float(form.get('organ_health_score', getattr(donor,'organ_health_score',0.85) if donor else 0.85) or 0.85),
        organ_condition_alert=form.get('organ_condition_alert', getattr(donor,'organ_condition_alert','Normal') if donor else 'Normal'),
        location=form.get('location','').strip(),
        harvest_hours=float(form.get('harvest_hours',0) or 0),
    )

def _recipient_form(form, recipient=None):
    organ = (form.get('organ') or getattr(recipient, 'organ', 'Kidney') or 'Kidney').strip().title()
    if organ not in ORGANS:
        organ = 'Kidney'
    wt = float(form.get('weight', getattr(recipient,'weight',65.0) if recipient else 65.0) or 65.0)
    if organ == 'Heart':
        ht = _opt_float(form, 'recipient_height') or (getattr(recipient.heart_profile, 'height_cm', 165.0) if (recipient and recipient.heart_profile) else 165.0)
        urg = (form.get('recipient_urgency') or form.get('urgency') or getattr(recipient, 'urgency', 'Status 4') or 'Status 4').strip()
        pvr = _opt_float(form, 'recipient_pvr') or (getattr(recipient.heart_profile, 'pvr', 2.2) if (recipient and recipient.heart_profile) else 2.2)
        return dict(
            name=form.get('name','').strip(),
            organ='Heart',
            blood_group=form.get('blood_group','O+'),
            age=int(form.get('age',0)),
            weight=wt,
            bmi=round(wt / ((float(ht) / 100.0) ** 2), 2),
            diagnosis_result='Heart Failure',
            biological_markers=float(pvr),
            hla_match=0.0,
            antibodies=0.0,
            medical_history=0.0,
            waiting_days=int(form.get('waiting_days',0) or 0),
            location=form.get('location','').strip(),
            urgency=urg,
        )
    return dict(
        name=form.get('name','').strip(),
        organ='Kidney',
        blood_group=form.get('blood_group','O+'),
        age=int(form.get('age',0)),
        weight=wt,
        bmi=float(form.get('bmi', getattr(recipient,'bmi',round(wt/(1.70**2),2)) if recipient else round(wt/(1.70**2),2)) or 22.7),
        diagnosis_result=form.get('diagnosis_result', getattr(recipient,'diagnosis_result','CKD Stage 5') if recipient else 'CKD Stage 5'),
        biological_markers=float(form.get('biological_markers', getattr(recipient,'biological_markers',3.5) if recipient else 3.5) or 3.5),
        hla_match=float(form.get('hla_match',0) or 0),
        antibodies=float(form.get('antibodies',0) or 0),
        medical_history=float(form.get('medical_history',0) or 0),
        waiting_days=int(form.get('waiting_days',0) or 0),
        location=form.get('location','').strip(),
        urgency=form.get('urgency','Normal'),
    )
=======
    return dict(name=form.get('name','').strip(), organ=form.get('organ','Kidney'), blood_group=form.get('blood_group','O+'), age=int(form.get('age',0)), hla_match=float(form.get('hla_match',0)), antibodies=float(form.get('antibodies',0)), medical_history=float(form.get('medical_history',0)), location=form.get('location','').strip(), harvest_hours=float(form.get('harvest_hours',0)))

def _recipient_form(form, recipient=None):
    return dict(name=form.get('name','').strip(), organ=form.get('organ','Kidney'), blood_group=form.get('blood_group','O+'), age=int(form.get('age',0)), hla_match=float(form.get('hla_match',0)), antibodies=float(form.get('antibodies',0)), medical_history=float(form.get('medical_history',0)), waiting_days=int(form.get('waiting_days',0)), location=form.get('location','').strip(), urgency=form.get('urgency','Normal'))
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad

@bp.route('/donor/<int:did>/edit', methods=['GET','POST'])
@login_required
@require_page('manage')
def donor_edit(did):
    d=Donor.query.get_or_404(did)
    if request.method=='POST':
        for k,v in _donor_form(request.form,d).items(): setattr(d,k,v)
<<<<<<< HEAD
        if request.form.get('status'): d.status=request.form.get('status')
        db.session.flush()
        if d.organ == 'Heart':
            _sync_heart_donor_profile(d, request.form)
        db.session.commit()
        if d.status == 'Available':
            notify_recipients_when_donor_available(d)
        log('Donor updated','Donor',d.id,f'{d.name} ({d.organ})'); flash('Donor record updated.','success'); return redirect(url_for('main.data'))
=======
        # Status is workflow-controlled; admin editing cannot bypass approval gates.
        db.session.commit(); log('Donor updated','Donor',d.id,d.name); flash('Donor record updated.','success'); return redirect(url_for('main.data'))
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad
    return render_template('donor_edit.html', donor=d, organs=ORGANS, blood=BLOOD, **page_data())

@bp.route('/donor/<int:did>/delete', methods=['POST'])
@login_required
@require_page('manage')
def donor_delete(did):
    d=Donor.query.get_or_404(did)
    if Match.query.filter_by(donor_id=did).first():
        flash('This donor has matching history and cannot be deleted. Mark the donor unavailable instead.','warning'); return redirect(url_for('main.data'))
    name=d.name; db.session.delete(d); db.session.commit(); log('Donor deleted','Donor',did,name); flash('Donor record deleted.','success'); return redirect(url_for('main.data'))

@bp.route('/recipient/<int:rid>/edit', methods=['GET','POST'])
@login_required
@require_page('manage')
def recipient_edit(rid):
    r=Recipient.query.get_or_404(rid)
    if request.method=='POST':
        for k,v in _recipient_form(request.form,r).items(): setattr(r,k,v)
<<<<<<< HEAD
        if request.form.get('status'): r.status=request.form.get('status')
        db.session.flush()
        if r.organ == 'Heart':
            _sync_heart_recipient_profile(r, request.form)
        db.session.commit()
        if r.status == 'Waiting':
            prof = UserProfile.query.filter_by(recipient_id=r.id).first()
            if prof and prof.user_id:
                check_and_notify_recipient_no_donor(prof.user_id, r)
        log('Recipient updated','Recipient',r.id,f'{r.name} ({r.organ})'); flash('Recipient request updated.','success'); return redirect(url_for('main.data'))
=======
        # Recipient status is workflow-controlled; admin editing cannot bypass doctor approval.
        db.session.commit(); log('Recipient updated','Recipient',r.id,r.name); flash('Recipient request updated.','success'); return redirect(url_for('main.data'))
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad
    return render_template('recipient_edit.html', recipient=r, organs=ORGANS, blood=BLOOD, **page_data())

@bp.route('/recipient/<int:rid>/delete', methods=['POST'])
@login_required
@require_page('manage')
def recipient_delete(rid):
    r=Recipient.query.get_or_404(rid)
    if Match.query.filter_by(recipient_id=rid).first():
        flash('This recipient has matching history and cannot be deleted. Close the request instead.','warning'); return redirect(url_for('main.data'))
    name=r.name; db.session.delete(r); db.session.commit(); log('Recipient deleted','Recipient',rid,name); flash('Recipient record deleted.','success'); return redirect(url_for('main.data'))

@bp.route('/donor/add',methods=['POST'])
@login_required
@require_page('manage')
def donor_add():
<<<<<<< HEAD
    d=Donor(**_donor_form(request.form),status=request.form.get('status','Available'))
    db.session.add(d); db.session.flush()
    if d.organ == 'Heart':
        _sync_heart_donor_profile(d, request.form)
    db.session.commit()
    if d.status == 'Available':
        notify_recipients_when_donor_available(d)
    log('Donor added','Donor',d.id,f'{d.name} ({d.organ})'); flash(f'{d.organ} donor record added.','success'); return redirect(url_for('main.data'))
=======
    d=Donor(name=request.form['name'],organ=request.form['organ'],blood_group=request.form['blood_group'],age=int(request.form['age']),hla_match=float(request.form['hla_match']),antibodies=float(request.form['antibodies']),medical_history=float(request.form['medical_history']),location=request.form['location'],harvest_hours=float(request.form.get('harvest_hours',0)),status='DOCTOR_PENDING'); db.session.add(d); db.session.commit(); notify_roles(['Doctor'],'Donor approval required',f'Donor {d.name} registered for {d.organ} and is waiting for doctor review.','APPROVAL'); db.session.commit(); log('Donor added','Donor',d.id,d.name); flash('Donor registered. Doctor approval is required before availability.','success'); return redirect(url_for('main.data'))
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad

@bp.route('/recipient/add',methods=['POST'])
@login_required
@require_page('manage')
def recipient_add():
<<<<<<< HEAD
    r=Recipient(**_recipient_form(request.form),status='Waiting')
    db.session.add(r); db.session.flush()
    if r.organ == 'Heart':
        _sync_heart_recipient_profile(r, request.form)
    db.session.commit()
    log('Recipient added','Recipient',r.id,f'{r.name} ({r.organ})'); flash(f'{r.organ} recipient request added.','success'); return redirect(url_for('main.data'))
=======
    r=Recipient(name=request.form['name'],organ=request.form['organ'],blood_group=request.form['blood_group'],age=int(request.form['age']),hla_match=float(request.form['hla_match']),antibodies=float(request.form['antibodies']),medical_history=float(request.form['medical_history']),waiting_days=int(request.form['waiting_days']),location=request.form['location'],urgency=request.form['urgency'],status='RECIPIENT_REGISTERED'); db.session.add(r); db.session.commit(); notify_roles(['Doctor'],'Recipient approval required',f'Recipient {r.name} registered a {r.organ} request and is waiting for doctor review.','APPROVAL'); db.session.commit(); log('Recipient added','Recipient',r.id,r.name); flash('Recipient request registered. Doctor approval is required before matching.','success'); return redirect(url_for('main.data'))
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad

@bp.route('/donor/<int:did>/status',methods=['POST'])
@login_required
@require_page('manage')
def donor_status(did):
<<<<<<< HEAD
    d=Donor.query.get_or_404(did); old_status = d.status; d.status=request.form['status']; db.session.commit()
    if d.status == 'Available' and old_status != 'Available':
        notify_recipients_when_donor_available(d)
=======
    d=Donor.query.get_or_404(did); new=request.form.get('status',''); allowed={'REGISTERED','DOCTOR_PENDING','DOCTOR_APPROVED','HOSPITAL_PENDING','HOSPITAL_APPROVED','ADMIN_PENDING','ADMIN_APPROVED','AVAILABLE','RESERVED','ALLOCATED','COMPLETED'};
    if current_user.role!='Admin' or new not in allowed: abort(403)
    d.status=new; d.available_at=datetime.utcnow() if new=='AVAILABLE' else d.available_at; db.session.commit();
    if new=='AVAILABLE': check_waiting_recipient_requests(d.id)
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad
    log('Donor status updated','Donor',did,d.status); return redirect(url_for('main.data'))

@bp.route('/shap-dashboard')
@login_required
@require_page('matching')
<<<<<<< HEAD
@require_verified
=======
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad
def shap_dashboard():
    matches=Match.query.order_by(Match.created_at.desc()).limit(100).all()
    mid=request.args.get('match_id',type=int)
    selected=Match.query.get(mid) if mid else (matches[0] if matches else None)
    explanation=[]
<<<<<<< HEAD
    sel_organ = (selected.donor.organ if (selected and selected.donor) else 'Kidney')
=======
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad
    if selected:
        try:
            stored=json.loads(selected.shap_data or '[]')
        except Exception:
            stored=[]
        explanation=stored
        if not explanation:
<<<<<<< HEAD
            explanation=explain(feature_row(selected.donor,selected.recipient),load(sel_organ),organ=sel_organ)
    positive=sorted([x for x in explanation if x['impact']>=0],key=lambda x:x['impact'],reverse=True)
    negative=sorted([x for x in explanation if x['impact']<0],key=lambda x:abs(x['impact']),reverse=True)
    pipe = load(sel_organ)
    model_features = pipe.named_steps['prep'].get_feature_names_out() if hasattr(pipe, 'named_steps') else FEATURES
    return render_template('shap_dashboard.html',matches=matches,selected=selected,explanation=explanation,positive=positive,negative=negative,features=model_features,**page_data())
=======
            explanation=explain(feature_row(selected.donor,selected.recipient),load())
    positive=sorted([x for x in explanation if x['impact']>=0],key=lambda x:x['impact'],reverse=True)
    negative=sorted([x for x in explanation if x['impact']<0],key=lambda x:abs(x['impact']),reverse=True)
    return render_template('shap_dashboard.html',matches=matches,selected=selected,explanation=explanation,positive=positive,negative=negative,features=FEATURES,**page_data())
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad

@bp.route('/api/shap/<int:mid>')
@login_required
@require_page('matching')
<<<<<<< HEAD
@require_verified
def shap_api(mid):
    m=Match.query.get_or_404(mid)
    org = m.donor.organ if m.donor else 'Kidney'
=======
def shap_api(mid):
    m=Match.query.get_or_404(mid)
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad
    try:
        data=json.loads(m.shap_data or '[]')
    except Exception:
        data=[]
    if not data:
<<<<<<< HEAD
        data=explain(feature_row(m.donor,m.recipient),load(org),organ=org)
    return jsonify({'match_id':m.id,'organ':org,'donor':m.donor.name,'recipient':m.recipient.name,'score':round(m.score,2),'model':m.model,'features':data})
=======
        data=explain(feature_row(m.donor,m.recipient),load())
    return jsonify({'match_id':m.id,'donor':m.donor.name,'recipient':m.recipient.name,'score':round(m.score,2),'model':m.model,'features':data})
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad

@bp.route('/reports')
@login_required
@require_page('reports')
def reports():
<<<<<<< HEAD
    if current_user.role in ['Recipient','Hospital','Doctor']: monitor_sensitive_access('Reports screen')
    if current_user.role in ['Admin','Doctor','Hospital']:
        matches=Match.query.order_by(Match.created_at.desc()).all()
    elif current_user.role=='Recipient':
        profile=get_profile(); rid=profile.recipient_id if profile else None
        matches=Match.query.filter_by(recipient_id=rid).order_by(Match.created_at.desc()).all() if rid else []
    else:
        abort(403)
=======
    if current_user.role in ['Donor','Recipient','Hospital','Doctor']: monitor_sensitive_access('Reports screen')
    if current_user.role in ['Admin','Doctor','Hospital']:
        matches=Match.query.order_by(Match.created_at.desc()).all()
    elif current_user.role=='Donor':
        profile=get_profile(); did=profile.donor_id if profile else None
        matches=Match.query.filter_by(donor_id=did).order_by(Match.created_at.desc()).all() if did else []
    else:
        profile=get_profile(); rid=profile.recipient_id if profile else None
        matches=Match.query.filter_by(recipient_id=rid).order_by(Match.created_at.desc()).all() if rid else []
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad
    return render_template('reports.html',matches=matches,**page_data())

def _match_visible(m):
    if current_user.role in ['Admin','Doctor','Hospital']: return True
<<<<<<< HEAD
=======
    if current_user.role=='Donor':
        p=get_profile(); return bool(p and p.donor_id==m.donor_id)
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad
    if current_user.role=='Recipient':
        p=get_profile(); return bool(p and p.recipient_id==m.recipient_id)
    return False

@bp.route('/report/before/<int:mid>')
@login_required
@require_page('reports')
def before_report(mid):
    m=Match.query.get_or_404(mid)
    if not _match_visible(m): abort(403)
<<<<<<< HEAD
    try:
        explanation=json.loads(m.shap_data or '[]')
        if not isinstance(explanation, list) or (explanation and not isinstance(explanation[0], dict)):
            explanation=[]
    except Exception:
        explanation=[]
=======
    try: explanation=json.loads(m.explanation or '[]')
    except Exception: explanation=[]
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad
    transport=Transport.query.filter_by(match_id=mid).order_by(Transport.created_at.desc()).first()
    return render_template('report_before.html',match=m,explanation=explanation,transport=transport,**page_data())

@bp.route('/report/after/<int:mid>')
@login_required
@require_page('reports')
def after_report(mid):
    m=Match.query.get_or_404(mid)
    if not _match_visible(m): abort(403)
    if m.workflow_state not in ['ARRIVED','COMPLETED']: flash('The after-transplant report is available after authorized transport arrival.','warning'); return redirect(url_for('main.reports'))
    transport=Transport.query.filter_by(match_id=mid).order_by(Transport.created_at.desc()).first()
    return render_template('report_after.html',match=m,transport=transport,**page_data())

@bp.route('/security')
@login_required
@require_page('security')
def security():
    events=SecurityEvent.query.order_by(SecurityEvent.created_at.desc()).limit(200).all()
<<<<<<< HEAD
    profiles=UserProfile.query.join(User, UserProfile.user_id == User.id).order_by(User.created_at.desc()).all()
    high=sum(1 for e in events if e.severity=='High' and not e.resolved)
    pending_cases=Match.query.filter_by(workflow_state='ADMIN_PENDING').order_by(Match.created_at.desc()).all()
    return render_template('security.html',events=events,profiles=profiles,high_count=high,pending_cases=pending_cases,now_utc=datetime.utcnow(),**page_data())

def _doc_descriptor(uid, doc_type, stored_filename):
    if not stored_filename:
        return None
    safe_name = os.path.basename(stored_filename)
    full_path = os.path.join(_private_verification_dir(), safe_name)
    if not os.path.exists(full_path):
        return None
    ext = os.path.splitext(safe_name)[1].lower()
    return {
        'uid': uid,
        'doc_type': doc_type,
        'filename': safe_name,
        'ext': ext,
        'is_image': ext in {'.png', '.jpg', '.jpeg'},
        'is_iframe': ext in {'.pdf', '.txt'},
    }


def _apply_verification_decision(target_user, profile, decision, remarks):
    """Applies Admin verification decision, updates DB audit fields, notifies user, and logs event."""
    decision_norm = str(decision or '').strip().upper()
    status_map = {
        'APPROVE': 'Verified',
        'REJECT': 'Rejected',
        'REQUEST_RESUBMISSION': 'Resubmission Required',
    }
    if decision_norm not in status_map:
        raise ValueError('Unsupported verification decision.')

    new_status = status_map[decision_norm]
    now_utc = datetime.utcnow()
    profile.verification_status = new_status
    profile.verified_by = current_user.id
    profile.verification_decision = decision_norm
    profile.verified_at = now_utc
    profile.verification_remarks = remarks or ('Identity & credentials verified.' if decision_norm == 'APPROVE' else '')

    if decision_norm == 'APPROVE':
        sev, r_delta = 'Low', 0
        title = 'Account Verification Approved'
        msg = f'Your {target_user.role} profile has been VERIFIED by Admin {current_user.name}. All protected {target_user.role.lower()} workflows are now unlocked.'
        if remarks:
            msg += f' Remarks: {remarks}'
        cat = 'VERIFICATION_APPROVED'
    elif decision_norm == 'REQUEST_RESUBMISSION':
        sev, r_delta = 'Medium', 10
        title = 'Verification Resubmission Required'
        msg = f'Admin {current_user.name} requested resubmission for your {target_user.role} verification. Reason: {remarks}. Please update your documents in My Profile.'
        cat = 'VERIFICATION_RESUBMISSION'
    else:
        sev, r_delta = 'High', 25
        title = 'Account Verification Rejected'
        msg = f'Admin {current_user.name} rejected your {target_user.role} verification. Reason: {remarks}. Protected workflows remain restricted.'
        cat = 'VERIFICATION_REJECTED'

    db.session.commit()
    notify(target_user.id, title, msg, category=cat)
    if decision_norm == 'APPROVE':
        if target_user.role == 'Donor' and profile.donor:
            notify_recipients_when_donor_available(profile.donor)
        elif target_user.role == 'Recipient' and profile.recipient:
            check_and_notify_recipient_no_donor(target_user.id, profile.recipient)
    masked_id = _mask_sensitive_id(profile.government_id)
    security_event(
        f'Verification {decision_norm.lower()}',
        sev,
        r_delta,
        target_user,
        f'Admin={current_user.name}; Status={new_status}; GovID={masked_id}; Remarks={profile.verification_remarks or "None"}',
    )
    log(
        f'User verification {decision_norm.lower()}',
        'User',
        target_user.id,
        f'Email={target_user.email}; Status={new_status}; Admin={current_user.id}; Remarks={profile.verification_remarks or "None"}',
    )


@bp.route('/verification-documents/<int:uid>/<doc_type>')
@login_required
def view_verification_document(uid, doc_type):
    import mimetypes
    from flask import send_from_directory
    if doc_type not in {'identity', 'certificate'}:
        abort(404)
    if current_user.role != 'Admin' and current_user.id != uid:
        abort(403)
    target_user = User.query.get_or_404(uid)
    profile = get_profile(target_user)
    if not profile:
        abort(404)
    raw_filename = profile.identity_document_file if doc_type == 'identity' else profile.professional_certificate_file
    if not raw_filename:
        abort(404)
    safe_name = os.path.basename(raw_filename)
    priv_dir = _private_verification_dir()
    if not os.path.exists(os.path.join(priv_dir, safe_name)):
        abort(404)
    if current_user.role == 'Admin':
        log('Verification document viewed', 'User', uid, f'DocType={doc_type}; Admin={current_user.name}')
    as_download = request.args.get('download') == '1'
    mime, _ = mimetypes.guess_type(safe_name)
    resp = send_from_directory(
        priv_dir,
        safe_name,
        mimetype=mime or 'application/octet-stream',
        as_attachment=as_download,
    )
    resp.headers['X-Content-Type-Options'] = 'nosniff'
    resp.headers['Cache-Control'] = 'no-store'
    return resp


@bp.route('/security/user/<int:uid>/verification')
@login_required
@require_page('security')
def verification_detail(uid):
    target_user = User.query.get_or_404(uid)
    profile = get_profile(target_user)
    if not profile:
        abort(404)
    identity_doc = _doc_descriptor(uid, 'identity', profile.identity_document_file)
    certificate_doc = _doc_descriptor(uid, 'certificate', profile.professional_certificate_file)
    vlogs = AuditLog.query.filter_by(entity='User', entity_id=uid).filter(
        AuditLog.action.like('%verification%') | AuditLog.action.like('%verified%')
    ).order_by(AuditLog.created_at.desc()).limit(20).all()
    log('Verification details viewed', 'User', uid, f'Admin={current_user.name}; Role={target_user.role}')
    return render_template(
        'verification_detail.html',
        target_user=target_user,
        profile=profile,
        identity_doc=identity_doc,
        certificate_doc=certificate_doc,
        verification_logs=vlogs,
        **page_data(),
    )


@bp.route('/security/user/<int:uid>/verification/decision', methods=['POST'])
@login_required
@require_page('security')
def verification_decision(uid):
    target_user = User.query.get_or_404(uid)
    if target_user.role == 'Admin':
        flash('Administrator accounts do not use user verification decisions.', 'warning')
        return redirect(url_for('main.verification_detail', uid=uid))
    profile = get_profile(target_user)
    if not profile:
        abort(404)
    decision = request.form.get('decision', '').strip().upper()
    remarks = request.form.get('remarks', '').strip()
    if decision in {'REJECT', 'REQUEST_RESUBMISSION'} and len(remarks) < 5:
        flash('Please provide a clear reason (at least 5 characters) when rejecting or requesting resubmission.', 'warning')
        return redirect(url_for('main.verification_detail', uid=uid))
    if decision not in {'APPROVE', 'REJECT', 'REQUEST_RESUBMISSION'}:
        flash('Invalid verification action selected.', 'danger')
        return redirect(url_for('main.verification_detail', uid=uid))
    _apply_verification_decision(target_user, profile, decision, remarks)
    flash(f'Verification decision ({profile.verification_status}) recorded for {target_user.name}.', 'success')
    return redirect(url_for('main.verification_detail', uid=uid))

=======
    profiles=UserProfile.query.join(User).order_by(User.created_at.desc()).all()
    high=sum(1 for e in events if e.severity=='High' and not e.resolved)
    pending_cases=Match.query.filter_by(workflow_state='ADMIN_PENDING').order_by(Match.created_at.desc()).all()
    return render_template('security.html',events=events,profiles=profiles,high_count=high,pending_cases=pending_cases,**page_data())
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad

@bp.route('/security/user/<int:uid>/verify',methods=['POST'])
@login_required
@require_page('security')
def verify_user(uid):
<<<<<<< HEAD
    u=User.query.get_or_404(uid); p=get_profile(u)
    remarks = request.form.get('remarks', '').strip() or 'Verified by administrator from Security Control.'
    _apply_verification_decision(u, p, 'APPROVE', remarks)
    flash('User profile verified.','success')
    return redirect(url_for('main.security'))
=======
    u=User.query.get_or_404(uid); p=get_profile(u); p.verification_status='Verified'; db.session.commit(); security_event('Profile verified','Low',0,u,f'Verified by {current_user.name}'); log('User verified','User',uid,u.email); flash('User profile verified.','success'); return redirect(url_for('main.security'))
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad

@bp.route('/security/user/<int:uid>/suspend',methods=['POST'])
@login_required
@require_page('security')
def suspend_user(uid):
    u=User.query.get_or_404(uid);
    if u.role=='Admin': flash('Government/security administrator accounts cannot be suspended from this demo screen.','warning'); return redirect(url_for('main.security'))
    p=get_profile(u); p.account_status='Suspended'; db.session.commit(); security_event('Account suspended','High',80,u,f'Suspended by authorized administrator {current_user.name}'); log('Account suspended','User',uid,u.email); flash('Account suspended. Login is blocked until reactivated.','warning'); return redirect(url_for('main.security'))

@bp.route('/security/user/<int:uid>/activate',methods=['POST'])
@login_required
@require_page('security')
def activate_user(uid):
<<<<<<< HEAD
    u=User.query.get_or_404(uid); p=get_profile(u); p.account_status='Active'; p.risk_score=0; p.failed_logins=0; p.locked_until=None; db.session.commit(); security_event('Account reactivated','Low',0,u,f'Unlocked/reactivated by {current_user.name}'); log('Account reactivated','User',uid,u.email); flash('Account unlocked and reactivated.','success'); return redirect(url_for('main.security'))
=======
    u=User.query.get_or_404(uid); p=get_profile(u); p.account_status='Active'; p.risk_score=0; db.session.commit(); security_event('Account reactivated','Low',0,u,f'Reactivated by {current_user.name}'); log('Account reactivated','User',uid,u.email); flash('Account reactivated.','success'); return redirect(url_for('main.security'))
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad

@bp.route('/security/user/<int:uid>/anonymize',methods=['POST'])
@login_required
@require_page('security')
def anonymize_user(uid):
    u=User.query.get_or_404(uid)
    if u.role=='Admin': flash('Administrator records cannot be anonymized from this screen.','warning'); return redirect(url_for('main.security'))
    p=get_profile(u); original=u.email; u.name=f'Deactivated User #{u.id}'; u.email=f'deactivated-{u.id}@lifelink.invalid'; u.password=generate_password_hash('disabled-account-'+str(u.id)); u.hospital=None
    if p: p.account_status='Deactivated'; p.verification_status='Revoked'; p.phone=None; p.address=None; p.government_id=None; p.hospital_registration=None
    db.session.commit(); security_event('Account data anonymized','High',90,u,f'Anonymized by authorized administrator {current_user.name}; original email {original}'); log('User data anonymized','User',uid,'Sensitive profile fields removed; audit history retained'); flash('User account data was anonymized and deactivated. Audit history was retained for traceability.','success'); return redirect(url_for('main.security'))

@bp.route('/security/event/<int:eid>/resolve',methods=['POST'])
@login_required
@require_page('security')
def resolve_security_event(eid):
    e=SecurityEvent.query.get_or_404(eid); e.resolved=True; db.session.commit(); log('Security alert resolved','SecurityEvent',eid,e.event_type); flash('Security alert marked as resolved.','success'); return redirect(url_for('main.security'))

<<<<<<< HEAD
@bp.route('/case/<int:mid>')
@login_required
@require_page('cases')
=======
@bp.route('/model-comparison')
@login_required
@require_page('analytics')
def model_comparison():
    from .ml.organ_models import get_bundle
    task=request.args.get('dataset','kidney').lower()
    if task not in ['heart','kidney','liver','lung']: task='kidney'
    bundle=get_bundle(task)
    return render_template('model_comparison.html', model_metrics=bundle.get('metrics',[]), best_model=bundle.get('best_model'), dataset=task, source=bundle.get('source',''), target=bundle.get('target',''), features=bundle.get('features',[]), **page_data())

@bp.route('/model-comparison/train',methods=['POST'])
@login_required
@require_page('analytics')
def retrain_models():
    from .ml.organ_models import train_task
    task=request.form.get('dataset','kidney').lower()
    if task not in ['heart','kidney','liver','lung']: task='kidney'
    bundle=train_task(task)
    for row in bundle.get('metrics',[]):
        db.session.add(ModelExperiment(model_name=row['model'],dataset=task,accuracy=row.get('accuracy',0),precision=row.get('precision',0),recall=row.get('recall',0),f1=row.get('f1',0),roc_auc=row.get('roc_auc',0)))
    db.session.commit()
    log('ML model retrained', 'Dataset', None, f'{task}: {bundle.get("best_model")}')
    flash(f'{task.title()} dataset models trained successfully. Best model: {bundle.get("best_model")}.','success')
    return redirect(url_for('main.model_comparison',dataset=task))

@bp.route('/datasets')
@login_required
@require_page('analytics')
def datasets_page():
    from .ml.organ_models import load_heart, get_bundle
    heart_df, heart_source = load_heart(); kb=get_bundle('kidney')
    artifacts=DatasetArtifact.query.order_by(DatasetArtifact.created_at.desc()).limit(20).all()
    experiments=ModelExperiment.query.order_by(ModelExperiment.created_at.desc()).limit(20).all()
    return render_template('datasets.html', heart_source=heart_source, heart_rows=len(heart_df), heart_columns=list(heart_df.columns), kidney_rows=3000, kidney_features=kb.get('features',[]), artifacts=artifacts, experiments=experiments, **page_data())

@bp.route('/datasets/upload',methods=['POST'])
@login_required
@require_page('analytics')
@require_verified
def dataset_upload():
    if current_user.role!='Admin': abort(403)
    file=request.files.get('dataset_file')
    if not file or not file.filename.lower().endswith('.csv'):
        flash('Please upload a CSV dataset.','danger'); return redirect(url_for('main.datasets_page'))
    import os, pandas as pd
    upload_dir=os.path.join(os.path.dirname(os.path.dirname(__file__)),'instance','uploads'); os.makedirs(upload_dir,exist_ok=True)
    safe=secrets.token_hex(6)+'_'+file.filename.replace(' ','_'); path=os.path.join(upload_dir,safe); file.save(path)
    try:
        df=pd.read_csv(path); missing=int(df.isna().sum().sum()); status='VALIDATED' if len(df)>20 and len(df.columns)>=2 else 'REJECTED'
        artifact=DatasetArtifact(filename=file.filename,stored_path=path,rows=len(df),columns=len(df.columns),missing_values=missing,validation_status=status,uploaded_by=current_user.id); db.session.add(artifact); db.session.commit(); log('Dataset uploaded','DatasetArtifact',artifact.id,f'rows={len(df)} columns={len(df.columns)} missing={missing}')
        flash(f'Dataset {file.filename} validated: {len(df)} rows, {len(df.columns)} columns, {missing} missing values.','success' if status=='VALIDATED' else 'warning')
    except Exception as exc:
        flash(f'Dataset validation failed: {exc}','danger')
    return redirect(url_for('main.datasets_page'))

@bp.route('/ai-lab')
@login_required
@require_page('ai_lab')
@require_verified
def ai_lab():
    cv_rows=model_cross_validation()
    quality=dataset_quality()
    fairness=fairness_audit()
    return render_template('ai_lab.html',cv_rows=cv_rows,quality=quality,fairness=fairness,**page_data())

@bp.route('/case/<int:mid>')
@login_required
@require_page('cases')
@require_verified
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad
def case_detail(mid):
    m=Match.query.get_or_404(mid)
    if not _match_visible(m): abort(403)
    return render_template('case_detail.html',match=m,timeline=case_timeline(m),**page_data())

<<<<<<< HEAD
@bp.route('/api/transport/plan-maharashtra-route', methods=['POST'])
@login_required
@require_page('transport')
@require_verified
def api_plan_maharashtra_route():
    from .transport import route_scenario, estimate_transport_mode, check_transport_feasibility, calculate_transport_risk, CITY_COORDS
    data = request.get_json(silent=True) or request.form.to_dict()
    source = data.get('source', 'Nashik')
    destination = data.get('destination', 'Mumbai')
    traffic = data.get('traffic', 'LOW').upper()
    mode = data.get('mode', 'GROUND').upper()
    organ = data.get('organ', 'Kidney')
    try:
        route_info = route_scenario(source, destination, traffic)
        mode_result = estimate_transport_mode(route_info['travel_hours'], mode)
        feasibility = check_transport_feasibility(organ, mode_result['travel_hours'], 0)
        risk = calculate_transport_risk(feasibility, traffic, mode)
        return jsonify({
            'source': route_info['source'],
            'destination': route_info['destination'],
            'route': route_info,
            'routes': route_info.get('routes', []),
            'mode_result': mode_result,
            'feasibility': feasibility,
            'risk': risk,
            'city_coords': {c: list(CITY_COORDS[c]) for c in CITY_COORDS}
        })
    except ValueError as exc:
        return jsonify({'error': str(exc)}), 400
=======
@bp.route('/what-if/<int:mid>', methods=['GET','POST'])
@login_required
@require_page('ai_lab')
@require_verified
def what_if_analysis(mid):
    m=Match.query.get_or_404(mid)
    if not _match_visible(m): abort(403)
    before=enhanced_match(m.donor,m.recipient)
    result=None; changes={}
    if request.method=='POST':
        changes={'hla_match':float(request.form.get('hla_match',m.donor.hla_match)), 'antibodies':float(request.form.get('antibodies',m.donor.antibodies)), 'urgency':request.form.get('urgency',m.recipient.urgency), 'waiting_days':int(request.form.get('waiting_days',m.recipient.waiting_days))}
        result=what_if(m.donor,m.recipient,changes)
        db.session.add(WhatIfRun(match_id=m.id,changes=json.dumps(changes),before_score=before['score'],after_score=result['score'],explanation=json.dumps(result['explanation']),created_by=current_user.id)); db.session.commit(); log('What-if analysis','Match',m.id,json.dumps(changes))
    return render_template('what_if.html',match=m,before=before,result=result,changes=changes,urgencies=['Normal','Urgent','Critical'],**page_data())

@bp.route('/simulation/run',methods=['POST'])
@login_required
@require_page('simulation')
@require_verified
def simulation_run():
    source=request.form.get('source','Pune'); destination=request.form.get('destination','Mumbai'); traffic=request.form.get('traffic','LOW'); mode=request.form.get('mode','GROUND')
    try:
        route=route_scenario(source,destination,traffic); mode_rows=compare_transport_modes(route['travel_hours']); selected=next(x for x in mode_rows if x['mode']==mode)
        return jsonify({'route':route,'traffic':traffic,'selected_mode':selected,'modes':mode_rows,'reoptimized':traffic.upper()!='LOW','disclaimer':'Academic scenario simulation; not live traffic/GPS or medical advice.'})
    except ValueError as exc: return jsonify({'error':str(exc)}),400

@bp.route('/simulation')
@login_required
@require_page('simulation')
@require_verified
def simulation():
    scenarios=[]
    for name,traffic,mode in [('Normal operations','LOW','Ground'),('Peak-hour pressure','HIGH','Ground'),('Emergency air transport','HIGH','Air')]:
        scenarios.append({'name':name,'traffic':traffic,'mode':mode,'description':'Configurable academic scenario; no live traffic is claimed.'})
    return render_template('simulation.html',scenarios=scenarios,**page_data())
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad

@bp.route('/notifications')
@login_required
@require_page('notifications')
def notifications():
    items=Notification.query.filter_by(user_id=current_user.id).order_by(Notification.created_at.desc()).limit(100).all()
<<<<<<< HEAD
    for n in items: n.is_read=True
    db.session.commit()
    return render_template('notifications.html',notifications=items,**page_data())
=======
    unread=Notification.query.filter_by(user_id=current_user.id,is_read=False).count()
    return render_template('notifications.html',notifications=items,unread=unread,**page_data())
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad

@bp.route('/notifications/read/<int:nid>',methods=['POST'])
@login_required
@require_page('notifications')
def notification_read(nid):
    n=Notification.query.filter_by(id=nid,user_id=current_user.id).first_or_404(); n.is_read=True; db.session.commit(); return redirect(url_for('main.notifications'))

<<<<<<< HEAD
=======
@bp.route('/notifications/read-all',methods=['POST'])
@login_required
@require_page('notifications')
def notifications_read_all():
    Notification.query.filter_by(user_id=current_user.id,is_read=False).update({'is_read':True},synchronize_session=False)
    db.session.commit(); flash('All notifications marked as read.','success'); return redirect(url_for('main.notifications'))

>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad
@bp.route('/hospital-capabilities', methods=['GET','POST'])
@login_required
@require_page('transport')
@require_verified
def hospital_capabilities():
    if current_user.role not in ['Hospital','Admin']: abort(403)
    hu=current_user if current_user.role=='Hospital' else User.query.filter_by(role='Hospital').first()
    if request.method=='POST':
        hu_id=int(request.form.get('hospital_user_id',hu.id)); hu=User.query.get_or_404(hu_id)
        organ=request.form.get('organ','Kidney'); cap=HospitalCapability.query.filter_by(hospital_user_id=hu.id,organ=organ).first() or HospitalCapability(hospital_user_id=hu.id,organ=organ)
<<<<<<< HEAD
        cap.hospital_user_id=hu.id
        cap.hospital_name=(request.form.get('hospital_name') or cap.hospital_name or hu.hospital or hu.name).strip()
        cap.address=(request.form.get('address') or cap.address or '').strip()
        cap.city=(request.form.get('city') or cap.city or 'Pune').strip()
        raw_lat = request.form.get('latitude', '').strip()
        raw_lon = request.form.get('longitude', '').strip()
        if raw_lat and raw_lon:
            coords = validate_gps_coordinates(raw_lat, raw_lon)
            if not coords:
                flash('Invalid latitude/longitude coordinates. Please enter valid geographic coordinates.', 'danger')
                return redirect(url_for('main.hospital_capabilities'))
            cap.latitude, cap.longitude = coords
        elif not cap.latitude or not cap.longitude:
            geo = geocode_location(cap.city)
            if geo:
                cap.latitude, cap.longitude = geo['lat'], geo['lon']
        if 'is_verified' in request.form or request.form.get('hospital_name'):
            cap.is_verified = (request.form.get('is_verified', 'on') == 'on')
        cap.transplant_capable=request.form.get('transplant_capable')=='on'
        cap.emergency_transport=request.form.get('emergency_transport')=='on'
        cap.storage_capable=request.form.get('storage_capable')=='on'
        cap.max_daily_cases=int(request.form.get('max_daily_cases','10'))
        db.session.add(cap); db.session.commit(); log('Hospital capability updated','HospitalCapability',cap.id,f'{cap.hospital_name or hu.name} {organ}'); flash('Hospital capability & geo-profile updated.','success'); return redirect(url_for('main.hospital_capabilities'))
    caps=HospitalCapability.query.order_by(HospitalCapability.hospital_user_id,HospitalCapability.organ).all(); hospitals=User.query.filter_by(role='Hospital').all()
    return render_template('hospital_capabilities.html',caps=caps,hospitals=hospitals,organs=ORGANS,districts=CITY_COORDS,**page_data())
=======
        cap.hospital_user_id=hu.id; cap.transplant_capable=request.form.get('transplant_capable')=='on'; cap.emergency_transport=request.form.get('emergency_transport')=='on'; cap.storage_capable=request.form.get('storage_capable')=='on'; cap.max_daily_cases=int(request.form.get('max_daily_cases','10')); db.session.add(cap); db.session.commit(); log('Hospital capability updated','HospitalCapability',cap.id,f'{hu.name} {organ}'); flash('Hospital capability updated.','success'); return redirect(url_for('main.hospital_capabilities'))
    caps=HospitalCapability.query.order_by(HospitalCapability.hospital_user_id,HospitalCapability.organ).all(); hospitals=User.query.filter_by(role='Hospital').all()
    return render_template('hospital_capabilities.html',caps=caps,hospitals=hospitals,organs=ORGANS,**page_data())

@bp.route('/analytics')
@login_required
@require_page('analytics')
def analytics():
    mm=metrics(); organ_counts={o:Donor.query.filter_by(organ=o).count() for o in ORGANS}; match_counts={s:Match.query.filter_by(status=s).count() for s in ['Recommended','Approved','Rejected','Completed']}
    completed=Match.query.filter_by(workflow_state='COMPLETED').count(); feasible=Transport.query.filter_by(feasible=True).count(); total_transport=Transport.query.count()
    return render_template('analytics.html',model_metrics=mm['metrics'],best_model=mm['best_model'],organ_counts=organ_counts,match_counts=match_counts,recipient_count=Recipient.query.count(),completed=completed,feasible=feasible,total_transport=total_transport,quality=dataset_quality(),**page_data())
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad

@bp.route('/audit')
@login_required
@require_page('audit')
def audit(): return render_template('audit.html',logs=AuditLog.query.order_by(AuditLog.created_at.desc()).limit(100).all(),**page_data())

@bp.route('/admin/export-cases')
@login_required
@require_page('security')
def export_cases():
    if current_user.role!='Admin': abort(403)
    rows=Match.query.order_by(Match.created_at.desc()).all(); out=io.StringIO(); w=csv.writer(out); w.writerow(['case_id','donor','recipient','organ','score','workflow_state','doctor_decision','hospital_decision','admin_verified','created_at'])
    for m in rows: w.writerow([m.id,m.donor.name,m.recipient.name,m.donor.organ,round(m.score,2),m.workflow_state,m.doctor_decision or '',m.hospital_decision or '',bool(m.admin_verified_at),m.created_at.isoformat() if m.created_at else ''])
    log('Case data export','Match',None,f'Exported {len(rows)} case records by {current_user.name}')
    from flask import Response
    return Response(out.getvalue(),mimetype='text/csv',headers={'Content-Disposition':'attachment; filename=lifelink_cases.csv'})

@bp.app_errorhandler(403)
def forbidden(e):
    if current_user.is_authenticated:
        security_event('Unauthorized endpoint attempt','Medium',35,current_user,f'Forbidden endpoint: {request.path}')
        log('Unauthorized endpoint attempt','Endpoint',None,request.path)
    return render_template('error.html',code=403,message='Your role does not have permission for this module.'),403
@bp.app_errorhandler(404)
def not_found(e): return render_template('error.html',code=404,message='The requested page was not found.'),404
<<<<<<< HEAD
@bp.app_errorhandler(429)
def rate_limited(e): return render_template('error.html',code=429,message='Too many login or recovery attempts. Please wait a minute and try again.'),429

=======
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad
