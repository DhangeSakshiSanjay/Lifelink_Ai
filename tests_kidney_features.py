import unittest
import json
from werkzeug.security import generate_password_hash
from app import create_app, db
from app.models import User, UserProfile, Donor, Recipient, Match, DonationRequest, Notification, HospitalCapability
from app.routes import ORGANS, check_and_notify_recipient_no_donor, notify_recipients_when_donor_available, notify_user_unique
from app.ml.engine import blood_compatibility, ORGANS as ENGINE_ORGANS
from app.ml.prediction import VALID_ORGANS

class LifeLinkKidneyProjectTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app({
            'TESTING': True,
            'SQLALCHEMY_DATABASE_URI': 'sqlite:///:memory:',
            'WTF_CSRF_ENABLED': False,
        })
        self.client = self.app.test_client()
        self.app_context = self.app.app_context()
        self.app_context.push()

        # Seed core users
        self.admin = User(name='Admin User', email='admin_t@lifelink.ai', password=generate_password_hash('pass123'), role='Admin')
        self.doctor = User(name='Dr. Test', email='doctor_t@lifelink.ai', password=generate_password_hash('pass123'), role='Doctor')
        self.hospital = User(name='Hospital Rep', email='hospital_t@lifelink.ai', password=generate_password_hash('pass123'), role='Hospital', hospital='Test Hospital')
        self.donor_user = User(name='Donor User', email='donor_t@lifelink.ai', password=generate_password_hash('pass123'), role='Donor')
        self.rec_user1 = User(name='Recipient One', email='rec1_t@lifelink.ai', password=generate_password_hash('pass123'), role='Recipient')
        self.rec_user2 = User(name='Recipient Two', email='rec2_t@lifelink.ai', password=generate_password_hash('pass123'), role='Recipient')

        db.session.add_all([self.admin, self.doctor, self.hospital, self.donor_user, self.rec_user1, self.rec_user2])
        db.session.commit()

        # Seed profiles
        self.p_admin = UserProfile(user_id=self.admin.id, verification_status='Verified', account_status='Active')
        self.p_doc = UserProfile(user_id=self.doctor.id, verification_status='Verified', account_status='Active')
        self.p_hosp = UserProfile(user_id=self.hospital.id, verification_status='Verified', account_status='Active')
        self.p_donor = UserProfile(user_id=self.donor_user.id, verification_status='Verified', account_status='Active')
        self.p_rec1 = UserProfile(user_id=self.rec_user1.id, verification_status='Verified', account_status='Active')
        self.p_rec2 = UserProfile(user_id=self.rec_user2.id, verification_status='Verified', account_status='Active')
        db.session.add_all([self.p_admin, self.p_doc, self.p_hosp, self.p_donor, self.p_rec1, self.p_rec2])
        db.session.commit()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.app_context.pop()

    def login(self, email, password='pass123'):
        return self.client.post('/login', data={'email': email, 'password': password}, follow_redirects=True)

    # 1. Dual Organ Type Support (Kidney preserved + Heart added)
    def test_only_kidney_organ_supported(self):
        self.assertEqual(ORGANS, ['Kidney', 'Heart'])
        self.assertEqual(VALID_ORGANS, {'Kidney', 'Heart'})
        self.assertEqual(set(ENGINE_ORGANS.keys()), {'Kidney', 'Heart'})

    # 2. Notification System: No suitable donor vs Matching donor available
    def test_notification_when_no_suitable_donor_available(self):
        # Mark all donors as unavailable so no suitable donor is currently available
        Donor.query.update({'status': 'Unavailable'})
        db.session.commit()

        # Recipient with B- blood group, and NO compatible donors available
        rec = Recipient(name='Recipient One', organ='Kidney', blood_group='B-', age=45, hla_match=85, antibodies=15, medical_history=10, waiting_days=100, location='Pune', urgency='Urgent', status='Waiting')
        db.session.add(rec)
        db.session.commit()
        self.p_rec1.recipient_id = rec.id
        db.session.commit()

        # Currently no compatible donors -> check notification
        check_and_notify_recipient_no_donor(self.rec_user1.id, rec)
        notifs = Notification.query.filter_by(user_id=self.rec_user1.id).all()
        self.assertEqual(len(notifs), 1)
        self.assertEqual(notifs[0].category, 'NO_DONOR_AVAILABLE')
        self.assertIn('not currently available', notifs[0].message)

        # Trigger again to test deduplication: should NOT create duplicate notification
        check_and_notify_recipient_no_donor(self.rec_user1.id, rec)
        notifs_after = Notification.query.filter_by(user_id=self.rec_user1.id).all()
        self.assertEqual(len(notifs_after), 1, "Duplicate notification must not be sent")

    def test_notification_when_matching_donor_becomes_available_later(self):
        # Recipient with A+ blood group waiting
        rec = Recipient(name='Recipient One', organ='Kidney', blood_group='A+', age=38, hla_match=90, antibodies=10, medical_history=10, waiting_days=120, location='Mumbai', urgency='Urgent', status='Waiting')
        db.session.add(rec)
        db.session.commit()
        self.p_rec1.recipient_id = rec.id
        db.session.commit()

        # Add a compatible donor (A+ donor is compatible with A+ recipient) with status 'Available'
        donor = Donor(name='Rajesh Patil', organ='Kidney', blood_group='A+', age=35, hla_match=92, antibodies=12, medical_history=10, location='Pune', harvest_hours=5, status='Available')
        db.session.add(donor)
        db.session.commit()

        # Donor becomes available -> notify waiting recipients
        notify_recipients_when_donor_available(donor)
        notifs = Notification.query.filter_by(user_id=self.rec_user1.id, category='DONOR_AVAILABLE').all()
        self.assertEqual(len(notifs), 1)
        self.assertIn('Rajesh Patil', notifs[0].message)
        self.assertIn('kidney', notifs[0].message.lower())

        # Repeat trigger -> deduplication prevents duplicate spam
        notify_recipients_when_donor_available(donor)
        notifs_after = Notification.query.filter_by(user_id=self.rec_user1.id, category='DONOR_AVAILABLE').all()
        self.assertEqual(len(notifs_after), 1, "Duplicate notifications must be prevented")

    # 3. Recipient Dashboard Restrictions
    def test_recipient_dashboard_and_privacy_restrictions(self):
        rec1 = Recipient(name='Recipient One', organ='Kidney', blood_group='O+', age=40, hla_match=85, antibodies=15, medical_history=10, waiting_days=100, location='Pune', urgency='Urgent', status='Waiting', medical_report_file='rec1_rep.txt')
        rec2 = Recipient(name='Recipient Two', organ='Kidney', blood_group='A+', age=50, hla_match=80, antibodies=20, medical_history=15, waiting_days=200, location='Nashik', urgency='Normal', status='Waiting', medical_report_file='rec2_rep.txt')
        donor = Donor(name='Donor Test', organ='Kidney', blood_group='O+', age=32, hla_match=90, antibodies=10, medical_history=10, location='Pune', harvest_hours=4, status='Available')
        db.session.add_all([rec1, rec2, donor])
        db.session.commit()

        self.p_rec1.recipient_id = rec1.id
        self.p_rec2.recipient_id = rec2.id
        db.session.commit()

        # Match 1 belongs to rec1, Match 2 belongs to rec2
        m1 = Match(donor_id=donor.id, recipient_id=rec1.id, score=92.5, workflow_state='DOCTOR_PENDING', status='Recommended')
        m2 = Match(donor_id=donor.id, recipient_id=rec2.id, score=88.0, workflow_state='DOCTOR_PENDING', status='Recommended')
        db.session.add_all([m1, m2])
        db.session.commit()

        # Log in as Recipient One
        self.login('rec1_t@lifelink.ai')

        # Recipient One can view own dashboard
        resp = self.client.get('/dashboard')
        self.assertEqual(resp.status_code, 200)
        content = resp.data.decode('utf-8')
        self.assertIn('Recipient / Patient Portal', content)
        self.assertIn('Recipient One', content)
        self.assertNotIn('Recipient Two', content)  # Must not see other recipients

        # Recipient One can view own case
        resp_case1 = self.client.get(f'/case/{m1.id}')
        self.assertEqual(resp_case1.status_code, 200)

        # Recipient One MUST NOT be able to view Recipient Two's case (403)
        resp_case2 = self.client.get(f'/case/{m2.id}')
        self.assertEqual(resp_case2.status_code, 403)

        # Recipient One MUST NOT be able to view Recipient Two's medical report (403)
        resp_rep2 = self.client.get(f'/medical-reports/{rec2.medical_report_file}')
        self.assertEqual(resp_rep2.status_code, 403)

        # Recipient One CAN view own medical report
        resp_rep1 = self.client.get(f'/medical-reports/{rec1.medical_report_file}')
        self.assertEqual(resp_rep1.status_code, 200)

    # 4. Doctor Clinical Decision Acceptance and Rejection Visible to Recipient
    def test_recipient_views_doctor_decisions(self):
        rec = Recipient(name='Recipient One', organ='Kidney', blood_group='O+', age=40, hla_match=85, antibodies=15, medical_history=10, waiting_days=100, location='Pune', urgency='Urgent', status='Waiting')
        donor = Donor(name='Donor Test', organ='Kidney', blood_group='O+', age=32, hla_match=90, antibodies=10, medical_history=10, location='Pune', harvest_hours=4, status='Available')
        db.session.add_all([rec, donor])
        db.session.commit()
        self.p_rec1.recipient_id = rec.id
        db.session.commit()

        m = Match(donor_id=donor.id, recipient_id=rec.id, score=94.0, workflow_state='DOCTOR_PENDING', status='Recommended')
        db.session.add(m)
        db.session.commit()

        # Doctor logs in and accepts the match
        self.login('doctor_t@lifelink.ai')
        resp_approve = self.client.post(f'/approve/{m.id}', data={'reason': 'Excellent HLA match and crossmatch negative'}, follow_redirects=True)
        self.assertEqual(resp_approve.status_code, 200)

        m_updated = db.session.get(Match, m.id)
        self.assertEqual(m_updated.doctor_decision, 'ACCEPT')
        self.assertEqual(m_updated.workflow_state, 'HOSPITAL_PENDING')

        # Recipient logs in and views dashboard
        self.login('rec1_t@lifelink.ai')
        resp_rec = self.client.get('/dashboard')
        self.assertEqual(resp_rec.status_code, 200)
        content = resp_rec.data.decode('utf-8')
        self.assertIn('Accepted by Doctor', content)

    # 5. Donor Dashboard Restrictions
    def test_donor_dashboard_restrictions_and_privacy(self):
        donor = Donor(name='Donor User', organ='Kidney', blood_group='O+', age=30, hla_match=95, antibodies=5, medical_history=5, location='Pune', harvest_hours=4, status='Available', medical_report_file='donor_user_rep.txt')
        rec = Recipient(name='Private Recipient Name', organ='Kidney', blood_group='O+', age=42, hla_match=88, antibodies=12, medical_history=10, waiting_days=150, location='Private Address', urgency='Critical', status='Waiting', medical_report_file='priv_rec.txt')
        db.session.add_all([donor, rec])
        db.session.commit()
        self.p_donor.donor_id = donor.id
        db.session.commit()

        # Recipient sends donation request to donor
        d_req = DonationRequest(donor_id=donor.id, recipient_id=rec.id, organ='Kidney', score=91.0, status='REQUESTED')
        db.session.add(d_req)
        db.session.commit()

        # Log in as Donor
        self.login('donor_t@lifelink.ai')

        # Donor can access own dashboard
        resp = self.client.get('/dashboard')
        self.assertEqual(resp.status_code, 200)
        content = resp.data.decode('utf-8')
        self.assertIn('Donor Portal', content)
        self.assertIn('Patient Request #', content)
        # Recipient private name & location must NOT be displayed to donor
        self.assertNotIn('Private Recipient Name', content)
        self.assertNotIn('Private Address', content)

        # Donor CANNOT access reports (403)
        resp_rep = self.client.get('/reports')
        self.assertEqual(resp_rep.status_code, 403)

        # Donor CANNOT access /cases or /case/<id> (403)
        resp_case = self.client.get('/case/1')
        self.assertEqual(resp_case.status_code, 403)

        # Donor CANNOT access recipient medical reports (403)
        resp_med = self.client.get(f'/medical-reports/{rec.medical_report_file}')
        self.assertEqual(resp_med.status_code, 403)

        # Donor CANNOT access admin / data / matching routes (403); Donor CAN view /transport (200); simulation deleted (404)
        self.assertEqual(self.client.get('/data').status_code, 403)
        self.assertEqual(self.client.get('/matching').status_code, 403)
        self.assertEqual(self.client.get('/transport').status_code, 200)
        self.assertEqual(self.client.get('/simulation').status_code, 404)

        # Donor CAN view own profile
        resp_prof = self.client.get('/profile')
        self.assertEqual(resp_prof.status_code, 200)

    # 6. Admin, Doctor, and Hospital retain full authorized functions
    def test_authorized_roles_retain_access(self):
        # Doctor
        self.login('doctor_t@lifelink.ai')
        self.assertEqual(self.client.get('/dashboard').status_code, 200)
        self.assertEqual(self.client.get('/matching').status_code, 200)
        self.assertEqual(self.client.get('/approvals').status_code, 200)
        self.assertEqual(self.client.get('/reports').status_code, 200)

        # Hospital
        self.login('hospital_t@lifelink.ai')
        self.assertEqual(self.client.get('/dashboard').status_code, 200)
        self.assertEqual(self.client.get('/transport').status_code, 200)
        self.assertEqual(self.client.get('/hospital-capabilities').status_code, 200)

        # Admin
        self.login('admin_t@lifelink.ai')
        self.assertEqual(self.client.get('/dashboard').status_code, 200)
        self.assertEqual(self.client.get('/security').status_code, 200)
        self.assertEqual(self.client.get('/data').status_code, 200)
        self.assertEqual(self.client.get('/audit').status_code, 200)

    # 7. Admin Dashboard Sign Out Option
    def test_admin_dashboard_has_signout_option(self):
        self.login('admin_t@lifelink.ai')
        resp = self.client.get('/dashboard')
        self.assertEqual(resp.status_code, 200)
        content = resp.data.decode('utf-8')

        # Check sign out button in topbar and action panel
        self.assertIn('/logout', content)
        self.assertIn('admin-signout-btn', content)
        self.assertIn('Sign out account', content)

        # Execute sign out
        resp_logout = self.client.get('/logout', follow_redirects=True)
        self.assertEqual(resp_logout.status_code, 200)
        logout_content = resp_logout.data.decode('utf-8')
        self.assertIn('signed out successfully', logout_content)

        # Protected dashboard should now redirect unauthenticated user to login
        resp_dash_after = self.client.get('/dashboard')
        self.assertEqual(resp_dash_after.status_code, 302)
        self.assertIn('/login', resp_dash_after.location)

    # 8. Complete Notification and RBAC Workflow Test
    def test_complete_notification_and_rbac_workflow(self):
        # 1. Reset donors to Unavailable to test recipient when NO suitable donor is available
        Donor.query.update({'status': 'Unavailable'})
        db.session.commit()

        # Recipient with AB- waiting
        rec = Recipient(name='Recipient Waiting AB-', organ='Kidney', blood_group='AB-', age=45, hla_match=85, antibodies=15, medical_history=10, waiting_days=100, location='Pune', urgency='Urgent', status='Waiting')
        db.session.add(rec)
        db.session.commit()
        self.p_rec1.recipient_id = rec.id
        db.session.commit()

        # Recipient logs in and views dashboard
        self.login('rec1_t@lifelink.ai')
        resp = self.client.get('/dashboard')
        self.assertEqual(resp.status_code, 200)
        content = resp.data.decode('utf-8')
        self.assertIn('No Suitable Kidney Donor Currently Available', content)

        # Verified 1 NO_DONOR_AVAILABLE notification sent
        notifs_no = Notification.query.filter_by(user_id=self.rec_user1.id, category='NO_DONOR_AVAILABLE').all()
        self.assertEqual(len(notifs_no), 1)

        # Reload dashboard -> zero duplicates
        resp_reload = self.client.get('/dashboard')
        self.assertEqual(resp_reload.status_code, 200)
        notifs_no_after = Notification.query.filter_by(user_id=self.rec_user1.id, category='NO_DONOR_AVAILABLE').all()
        self.assertEqual(len(notifs_no_after), 1)

        # 2. A suitable donor becomes available later (e.g. AB- donor added or updated to Available)
        donor = Donor(name='Donor Latent Hero', organ='Kidney', blood_group='AB-', age=29, hla_match=93, antibodies=8, medical_history=5, location='Mumbai', harvest_hours=3, status='Available')
        db.session.add(donor)
        db.session.commit()
        notify_recipients_when_donor_available(donor)

        # Recipient received DONOR_AVAILABLE notification
        notifs_avail = Notification.query.filter_by(user_id=self.rec_user1.id, category='DONOR_AVAILABLE').all()
        self.assertEqual(len(notifs_avail), 1)
        self.assertIn('Donor Latent Hero', notifs_avail[0].message)

        # Recipient dashboard now reflects the new donor directly
        resp_avail = self.client.get('/dashboard')
        self.assertEqual(resp_avail.status_code, 200)
        content_avail = resp_avail.data.decode('utf-8')
        self.assertIn('Donor Latent Hero', content_avail)
        self.assertIn('MATCHING DONOR NOW AVAILABLE', content_avail)

        # Dashboard reload doesn't duplicate
        resp_avail2 = self.client.get('/dashboard')
        self.assertEqual(resp_avail2.status_code, 200)
        self.assertEqual(Notification.query.filter_by(user_id=self.rec_user1.id, category='DONOR_AVAILABLE').count(), 1)

        # 3. Another recipient logs in when suitable donor IS ALREADY available
        rec2 = Recipient(name='Recipient Lucky AB-', organ='Kidney', blood_group='AB-', age=30, hla_match=90, antibodies=10, medical_history=10, waiting_days=10, location='Pune', urgency='Normal', status='Waiting')
        db.session.add(rec2)
        db.session.commit()
        self.p_rec2.recipient_id = rec2.id
        db.session.commit()

        self.login('rec2_t@lifelink.ai')
        resp_rec2 = self.client.get('/dashboard')
        self.assertEqual(resp_rec2.status_code, 200)
        content_rec2 = resp_rec2.data.decode('utf-8')
        self.assertIn('Compatible Kidney Donors are Available in the Registry!', content_rec2)

        # Recipient 2 did NOT get unnecessary NO_DONOR_AVAILABLE notification
        self.assertEqual(Notification.query.filter_by(user_id=self.rec_user2.id, category='NO_DONOR_AVAILABLE').count(), 0)
        # Recipient 2 did NOT get spammed with pre-existing donor notifications
        self.assertEqual(Notification.query.filter_by(user_id=self.rec_user2.id, category='DONOR_AVAILABLE').count(), 0)

        # 4. Strict RBAC Verification across roles
        # Donor cannot view registry data, matching, security, audit, or reports
        self.login('donor_t@lifelink.ai')
        self.assertEqual(self.client.get('/data').status_code, 403)
        self.assertEqual(self.client.get('/matching').status_code, 403)
        self.assertEqual(self.client.get('/security').status_code, 403)
        self.assertEqual(self.client.get('/audit').status_code, 403)
        self.assertEqual(self.client.get('/reports').status_code, 403)

        # Recipient cannot view security, audit, or data
        self.login('rec1_t@lifelink.ai')
        self.assertEqual(self.client.get('/security').status_code, 403)
        self.assertEqual(self.client.get('/audit').status_code, 403)
        self.assertEqual(self.client.get('/data').status_code, 403)

        # Recipient CAN view own notifications and own dashboard
        self.assertEqual(self.client.get('/notifications').status_code, 200)
        self.assertEqual(self.client.get('/dashboard').status_code, 200)

        # Doctor, Hospital, Admin retain their authorized capabilities
        self.login('doctor_t@lifelink.ai')
        self.assertEqual(self.client.get('/approvals').status_code, 200)
        self.assertEqual(self.client.get('/matching').status_code, 200)

        self.login('hospital_t@lifelink.ai')
        self.assertEqual(self.client.get('/transport').status_code, 200)
        self.assertEqual(self.client.get('/hospital-capabilities').status_code, 200)

        self.login('admin_t@lifelink.ai')
        self.assertEqual(self.client.get('/security').status_code, 200)
        self.assertEqual(self.client.get('/audit').status_code, 200)
        self.assertEqual(self.client.get('/data').status_code, 200)

    # 9. Analytics cleanup, no pre-seeded dummy donors, differentiated scores, rate limiting, and lockout/recovery
    def test_security_rate_limit_lockout_and_recovery(self):
        # Update phone/gov_id on rec1_t for safe recovery verification
        self.p_rec1.phone = '9876543210'
        self.p_rec1.government_id = 'ID-REC-1'
        db.session.commit()

        # 5 consecutive failed logins trigger 15-minute lockout
        for _ in range(5):
            r = self.client.post('/login', data={'email': 'rec1_t@lifelink.ai', 'password': 'wrong-password'}, follow_redirects=True)
            self.assertEqual(r.status_code, 200)

        prof = UserProfile.query.filter_by(user_id=self.rec_user1.id).first()
        self.assertIsNotNone(prof.locked_until)

        # Even valid password is blocked while locked
        r_locked = self.client.post('/login', data={'email': 'rec1_t@lifelink.ai', 'password': 'pass123'}, follow_redirects=True)
        self.assertIn('temporarily locked', r_locked.data.decode('utf-8').lower())

        # Safe self-service recovery unlocks account
        r_rec = self.client.post('/recover-account', data={
            'email': 'rec1_t@lifelink.ai',
            'phone': '9876543210',
            'government_id': 'ID-REC-1',
            'new_password': 'newpassword123',
        }, follow_redirects=True)
        self.assertEqual(r_rec.status_code, 200)
        self.assertIn('unlocked safely', r_rec.data.decode('utf-8').lower())

        # Login succeeds with recovered account and new password
        r_ok = self.login('rec1_t@lifelink.ai', 'newpassword123')
        self.assertIn('Recipient / Patient Portal', r_ok.data.decode('utf-8'))

    def test_login_rate_limiting_with_flask_limiter(self):
        self.app.config['ENABLE_RATE_LIMIT_IN_TESTS'] = True
        codes = []
        for _ in range(12):
            resp = self.client.post('/login', data={'email': 'nobody@lifelink.ai', 'password': 'bad'})
            codes.append(resp.status_code)
        self.assertIn(429, codes)

    def test_differentiated_donor_scores_and_no_analytics_or_ai_lab(self):
        # Verify no pre-seeded Donor A..R or Recipient 1..6 exist
        self.assertIsNone(Donor.query.filter(Donor.name.like('Donor A%')).first())
        self.assertIsNone(Recipient.query.filter(Recipient.name.like('Recipient 1%')).first())

        # Analytics, AI Research Lab, and Model Comparison routes/tabs are completely removed
        self.login('admin_t@lifelink.ai')
        self.assertEqual(self.client.get('/analytics').status_code, 404)
        self.assertEqual(self.client.get('/ai-lab').status_code, 404)
        self.assertEqual(self.client.get('/model-comparison').status_code, 404)

        # Register 2 different available donors and 1 recipient -> scores must be differentiated and < 100%
        d1 = Donor(name='Donor Optimal', organ='Kidney', blood_group='A+', age=36, weight=65.0, hla_match=94, antibodies=8, medical_history=8, medical_approval='Yes', organ_health_score=0.95, organ_condition_alert='Normal', location='Pune', harvest_hours=3, status='Available')
        d2 = Donor(name='Donor Moderate', organ='Kidney', blood_group='O+', age=56, weight=78.0, hla_match=76, antibodies=30, medical_history=28, medical_approval='Yes', organ_health_score=0.72, organ_condition_alert='Normal', location='Mumbai', harvest_hours=7, status='Available')
        rec = Recipient(name='Recipient One', organ='Kidney', blood_group='A+', age=38, weight=64.0, bmi=22.4, diagnosis_result='CKD Stage 5', biological_markers=3.4, hla_match=85, antibodies=15, medical_history=15, waiting_days=120, location='Pune', urgency='Urgent', status='Waiting')
        db.session.add_all([d1, d2, rec])
        db.session.commit()
        self.p_rec1.recipient_id = rec.id
        db.session.commit()

        from app.ai_lab import enhanced_match
        s1 = enhanced_match(d1, rec)['score']
        s2 = enhanced_match(d2, rec)['score']
        self.assertLess(s1, 100.0)
        self.assertLess(s2, 100.0)
        self.assertNotEqual(round(s1, 1), round(s2, 1))
        self.assertGreater(s1, s2)

if __name__ == '__main__':
    unittest.main()
