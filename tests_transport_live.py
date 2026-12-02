import json
import unittest
from unittest.mock import patch

from werkzeug.security import generate_password_hash

from app import create_app
from app.models import (
    db, User, UserProfile, Donor, Recipient, Match,
    DonationRequest, Notification, HospitalCapability, Transport, TransportEvent, AuditLog
)
from app.transport import plan_routes_with_live_fallback, validate_gps_coordinates


class TransportAndUxFixesTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app({
            'TESTING': True,
            'SQLALCHEMY_DATABASE_URI': 'sqlite:///:memory:',
            'ENABLE_RATE_LIMIT_IN_TESTS': False,
        })
        self.ctx = self.app.app_context()
        self.ctx.push()
        self.client = self.app.test_client()

        # Verify seeded hospital accounts exist cleanly
        self.hospital_pune = User.query.filter_by(email='hospital@lifelink.ai').first()
        self.hospital_mumbai = User.query.filter_by(email='kem.mumbai@lifelink.ai').first()
        self.admin = User.query.filter_by(email='admin@lifelink.ai').first()
        self.doctor = User.query.filter_by(email='doctor@lifelink.ai').first()

        # Pending donor & pending recipient (mimicking fresh /register accounts)
        self.donor_pending_user = User(
            name='Pending Donor', email='pending_donor@test.ai',
            password=generate_password_hash('pass1234'), role='Donor'
        )
        self.rec_pending_user = User(
            name='Pending Recipient', email='pending_rec@test.ai',
            password=generate_password_hash('pass1234'), role='Recipient'
        )
        # Extra verified doctor for isolation test
        self.other_doctor = User(
            name='Dr. Other', email='other_doctor@test.ai',
            password=generate_password_hash('pass1234'), role='Doctor'
        )
        db.session.add_all([self.donor_pending_user, self.rec_pending_user, self.other_doctor])
        db.session.flush()

        self.donor_unavail = Donor(
            name='Pending Donor', organ='Kidney', blood_group='O+', age=31,
            weight=68.0, hla_match=90, antibodies=8, medical_history=5,
            medical_approval='Yes', organ_health_score=0.92, organ_condition_alert='Normal',
            location='Pune', harvest_hours=1.5, status='Not Available',
            medical_report_file='pending_donor_report.txt'
        )
        self.donor_avail = Donor(
            name='Available Donor', organ='Kidney', blood_group='O+', age=29,
            weight=70.0, hla_match=94, antibodies=5, medical_history=5,
            medical_approval='Yes', organ_health_score=0.95, organ_condition_alert='Normal',
            location='Pune', harvest_hours=1.0, status='Available',
            medical_report_file='avail_donor_report.txt'
        )
        self.recipient = Recipient(
            name='Pending Recipient', organ='Kidney', blood_group='O+', age=35,
            weight=66.0, bmi=22.8, diagnosis_result='CKD Stage 5', biological_markers=3.2,
            hla_match=88, antibodies=12, medical_history=10,
            waiting_days=90, location='Mumbai', urgency='Urgent', status='Waiting',
            medical_report_file='pending_rec_report.txt'
        )
        db.session.add_all([self.donor_unavail, self.donor_avail, self.recipient])
        db.session.flush()

        db.session.add_all([
            UserProfile(user_id=self.donor_pending_user.id, donor_id=self.donor_unavail.id, verification_status='Pending', account_status='Active'),
            UserProfile(user_id=self.rec_pending_user.id, recipient_id=self.recipient.id, verification_status='Pending', account_status='Active'),
            UserProfile(user_id=self.other_doctor.id, verification_status='Verified', account_status='Active'),
        ])
        db.session.add(Notification(user_id=self.donor_pending_user.id, title='Welcome Donor', message='Profile created'))
        db.session.add(Notification(user_id=self.rec_pending_user.id, title='Welcome Recipient', message='Profile created'))
        db.session.commit()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.ctx.pop()

    def login(self, email, pw):
        self.client.get('/logout')
        return self.client.post('/login', data={'email': email, 'password': pw}, follow_redirects=False)

    def test_01_unavailable_donor_request_disabled_and_blocked(self):
        self.login('pending_rec@test.ai', 'pass1234')
        dash_html = self.client.get('/dashboard').data.decode('utf-8')
        self.assertIn('Verification Required', dash_html)

        # Unverified recipient cannot send request
        resp_unver = self.client.post('/patient/send-request', data={'donor_id': self.donor_avail.id})
        self.assertEqual(resp_unver.status_code, 403)
        self.assertEqual(DonationRequest.query.filter_by(recipient_id=self.recipient.id, donor_id=self.donor_avail.id).count(), 0)

        # Verify recipient account, then test unavailable vs available donor
        with self.app.app_context():
            rec_user = User.query.filter_by(email='pending_rec@test.ai').first()
            rec_user.profile.verification_status = 'Verified'
            db.session.commit()

        verified_dash = self.client.get('/dashboard').data.decode('utf-8')
        self.assertIn('Organ Not Available', verified_dash)

        resp = self.client.post('/patient/send-request', data={'donor_id': self.donor_unavail.id}, follow_redirects=True)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(DonationRequest.query.filter_by(recipient_id=self.recipient.id, donor_id=self.donor_unavail.id).count(), 0)

        # Available donor request succeeds
        resp_ok = self.client.post('/patient/send-request', data={'donor_id': self.donor_avail.id}, follow_redirects=True)
        self.assertEqual(resp_ok.status_code, 200)
        self.assertEqual(DonationRequest.query.filter_by(recipient_id=self.recipient.id, donor_id=self.donor_avail.id).count(), 1)

    def test_02_pending_donor_recipient_notifications_and_reports_no_403(self):
        # Pending Donor: /notifications works (200), read works, sidebar hides /reports
        self.login('pending_donor@test.ai', 'pass1234')
        n_resp = self.client.get('/notifications')
        self.assertEqual(n_resp.status_code, 200)
        donor_dash = self.client.get('/dashboard').data.decode('utf-8')
        self.assertNotIn('href="/reports"', donor_dash)

        dn = Notification.query.filter_by(user_id=self.donor_pending_user.id).first()
        r_read = self.client.post(f'/notifications/read/{dn.id}', follow_redirects=False)
        self.assertEqual(r_read.status_code, 302)

        # Pending Recipient: /notifications works (200) and /reports works (200)
        self.login('pending_rec@test.ai', 'pass1234')
        self.assertEqual(self.client.get('/notifications').status_code, 200)
        self.assertEqual(self.client.get('/reports').status_code, 200)

    def test_03_all_roles_transport_access_and_removed_analytics_ai_lab(self):
        # Doctor, Hospital, Admin, Donor, and Recipient can all view Organ Transport tab & NO user sees Analytics/AI Lab/Model Comparison
        for email, pw, extra_check in [
            ('doctor@lifelink.ai', 'doctor123', 'id="doctor-signout-btn"'),
            ('hospital@lifelink.ai', 'hospital123', 'id="hospital-signout-btn"'),
            ('admin@lifelink.ai', 'admin123', 'id="admin-signout-btn"'),
            ('pending_donor@test.ai', 'pass1234', 'href="/transport"'),
            ('pending_rec@test.ai', 'pass1234', 'href="/transport"'),
        ]:
            self.login(email, pw)
            dash = self.client.get('/dashboard').data.decode('utf-8')
            self.assertIn(extra_check, dash)
            self.assertIn('href="/transport"', dash)
            self.assertNotIn('href="/analytics"', dash)
            self.assertNotIn('href="/ai-lab"', dash)
            self.assertNotIn('href="/model-comparison"', dash)
            self.assertNotIn('href="/simulation"', dash)
            self.assertEqual(self.client.get('/transport').status_code, 200)
            self.assertEqual(self.client.get('/analytics').status_code, 404)
            self.assertEqual(self.client.get('/ai-lab').status_code, 404)
            self.assertEqual(self.client.get('/model-comparison').status_code, 404)
            self.assertEqual(self.client.get('/simulation').status_code, 404)

    def test_03b_mandatory_hospital_and_doctor_registration(self):
        # Missing mandatory fields for Hospital -> rejected, user NOT created
        bad_hosp = self.client.post('/register', data={
            'role': 'Hospital',
            'name': 'City Hosp Rep',
            'email': 'bad_hosp@test.ai',
            'password': 'password123',
            'phone': '9876543210',
            'government_id': 'GOV-H1',
            'address': 'Pune',
            'hospital': '',
            'hospital_registration': '',
        }, follow_redirects=True)
        self.assertEqual(bad_hosp.status_code, 200)
        self.assertIsNone(User.query.filter_by(email='bad_hosp@test.ai').first())

        # Valid complete Hospital registration -> succeeds
        ok_hosp = self.client.post('/register', data={
            'role': 'Hospital',
            'name': 'City Hosp Rep',
            'email': 'ok_hosp@test.ai',
            'password': 'password123',
            'phone': '9876543210',
            'government_id': 'GOV-H2',
            'address': 'Shivajinagar, Pune',
            'hospital': 'Deenanath Care Hospital',
            'hospital_registration': 'NABH-PU-901',
            'hospital_city': 'Pune',
            'unit_code': 'TX-ICU-02',
        }, follow_redirects=False)
        self.assertEqual(ok_hosp.status_code, 302)
        self.assertIsNotNone(User.query.filter_by(email='ok_hosp@test.ai', role='Hospital').first())

        # Missing mandatory fields for Doctor -> rejected, user NOT created
        bad_doc = self.client.post('/register', data={
            'role': 'Doctor',
            'name': 'Dr. Test',
            'email': 'bad_doc@test.ai',
            'password': 'password123',
            'phone': '9876543211',
            'government_id': 'GOV-D1',
            'address': 'Mumbai',
            'hospital': 'KEM Hospital',
            'hospital_registration': '',
            'specialization': '',
        }, follow_redirects=True)
        self.assertEqual(bad_doc.status_code, 200)
        self.assertIsNone(User.query.filter_by(email='bad_doc@test.ai').first())

        # Valid complete Doctor registration -> succeeds
        ok_doc = self.client.post('/register', data={
            'role': 'Doctor',
            'name': 'Dr. Priya Nair',
            'email': 'ok_doc@test.ai',
            'password': 'password123',
            'phone': '9876543212',
            'government_id': 'GOV-D2',
            'address': 'Parel, Mumbai',
            'hospital': 'KEM Organ Transplant Institute',
            'hospital_registration': 'MMC-2025-1122',
            'specialization': 'Transplant Nephrology',
        }, follow_redirects=False)
        self.assertEqual(ok_doc.status_code, 302)
        self.assertIsNotNone(User.query.filter_by(email='ok_doc@test.ai', role='Doctor').first())

        # Incomplete Donor registration rejected; complete Donor registration persists all matching factors
        bad_don = self.client.post('/register', data={
            'role': 'Donor',
            'name': 'Donor Missing',
            'email': 'bad_don@test.ai',
            'password': 'password123',
            'phone': '9876500001',
            'government_id': 'GOV-DN1',
            'address': 'Pune',
            'blood_group': 'O+',
            'age': '30',
            'weight': '68',
            'location': 'Pune',
            'organ_health_score': '0.90',
        }, follow_redirects=True)
        self.assertEqual(bad_don.status_code, 200)
        self.assertIsNone(User.query.filter_by(email='bad_don@test.ai').first())

        ok_don = self.client.post('/register', data={
            'role': 'Donor',
            'name': 'Donor Full',
            'email': 'ok_don@test.ai',
            'password': 'password123',
            'phone': '9876500002',
            'government_id': 'GOV-DN2',
            'address': 'Pune',
            'blood_group': 'O+',
            'age': '30',
            'weight': '68.5',
            'location': 'Pune',
            'organ_health_score': '0.91',
            'medical_approval': 'Yes',
            'organ_condition_alert': 'Normal',
            'hla_match': '92',
            'antibodies': '6',
            'medical_history': '8',
            'harvest_hours': '1.5',
        }, follow_redirects=False)
        self.assertEqual(ok_don.status_code, 302)
        don_rec = Donor.query.filter_by(name='Donor Full').first()
        self.assertIsNotNone(don_rec)
        self.assertEqual(don_rec.hla_match, 92.0)
        self.assertEqual(don_rec.antibodies, 6.0)
        self.assertEqual(don_rec.medical_history, 8.0)
        self.assertEqual(don_rec.harvest_hours, 1.5)

        # Complete Recipient registration persists all recipient-specific matching factors
        ok_rec = self.client.post('/register', data={
            'role': 'Recipient',
            'name': 'Recipient Full',
            'email': 'ok_rec@test.ai',
            'password': 'password123',
            'phone': '9876500003',
            'government_id': 'GOV-RC2',
            'address': 'Mumbai',
            'blood_group': 'O+',
            'age': '34',
            'weight': '64.0',
            'location': 'Mumbai',
            'urgency': 'Urgent',
            'diagnosis_result': 'CKD Stage 5',
            'bmi': '22.4',
            'biological_markers': '4.8',
            'waiting_days': '210',
            'medical_history': '14',
        }, follow_redirects=False)
        self.assertEqual(ok_rec.status_code, 302)
        rec_obj = Recipient.query.filter_by(name='Recipient Full').first()
        self.assertIsNotNone(rec_obj)
        self.assertEqual(rec_obj.biological_markers, 4.8)
        self.assertEqual(rec_obj.waiting_days, 210)
        self.assertEqual(rec_obj.medical_history, 14.0)

    def test_04_verified_hospital_selection_multiroute_and_blocked_fallback(self):
        # Add an unverified hospital that MUST NOT appear in verified API
        unv_user = User(name='Unverified Clinic', email='unv@test.ai', password=generate_password_hash('pass1234'), role='Hospital')
        db.session.add(unv_user)
        db.session.flush()
        db.session.add(UserProfile(user_id=unv_user.id, verification_status='Pending', account_status='Active'))
        db.session.add(HospitalCapability(hospital_user_id=unv_user.id, organ='Kidney', hospital_name='Unverified Clinic', city='Pune', latitude=18.5, longitude=73.8, is_verified=False))
        db.session.commit()

        self.login('hospital@lifelink.ai', 'hospital123')
        t_page = self.client.get('/transport')
        self.assertEqual(t_page.status_code, 200)
        t_html = t_page.data.decode('utf-8')
        self.assertIn('Pickup Hospital', t_html)
        self.assertIn('Delivery Hospital', t_html)
        self.assertIn('Sahyadri Transplant Center, Pune', t_html)
        self.assertIn('Vikhe Patil Memorial Hospital, Ahmednagar', t_html)

        h_resp = self.client.get('/api/transport/hospitals')
        self.assertEqual(h_resp.status_code, 200)
        h_list = h_resp.get_json()['hospitals']
        self.assertGreaterEqual(len(h_list), 36)
        self.assertNotIn(unv_user.id, [h['hospital_user_id'] for h in h_list])

        # Reject unverified hospital in /api/transport/routes
        bad_r = self.client.post('/api/transport/routes', json={
            'source_hospital_id': unv_user.id,
            'dest_hospital_id': self.hospital_mumbai.id
        })
        self.assertEqual(bad_r.status_code, 400)

        # Valid multi-route plan between Pune & Mumbai hospitals
        ok_r = self.client.post('/api/transport/routes', json={
            'source_hospital_id': self.hospital_pune.id,
            'dest_hospital_id': self.hospital_mumbai.id,
            'traffic': 'LOW',
            'mode': 'GROUND'
        })
        self.assertEqual(ok_r.status_code, 200)
        payload = ok_r.get_json()
        self.assertGreaterEqual(len(payload['routes']), 2)
        self.assertEqual(payload['data_source'], 'A_STAR_FALLBACK')
        self.assertFalse(payload['is_live_traffic'])
        best_count = sum(1 for r in payload['routes'] if r.get('is_best'))
        self.assertEqual(best_count, 1)
        # Actual Pune-Mumbai highway distance matches real ~140-155 km expressway & segment sums match total
        best_route = payload['best_route']
        self.assertTrue(135.0 <= best_route['distance_km'] <= 160.0)
        seg_sum = round(sum(s['road_km'] for s in best_route['segment_distances']), 1)
        self.assertAlmostEqual(best_route['distance_km'], seg_sum, delta=0.2)

        # Blocked corridor triggers automatic next-best recommendation
        blk_r = self.client.post('/api/transport/routes', json={
            'source_hospital_id': self.hospital_pune.id,
            'dest_hospital_id': self.hospital_mumbai.id,
            'traffic': 'LOW',
            'mode': 'GROUND',
            'blocked_route_index': 0
        })
        self.assertEqual(blk_r.status_code, 200)
        blk_data = blk_r.get_json()
        self.assertTrue(blk_data['primary_blocked'])
        self.assertEqual(blk_data['routes'][0]['route_status'], 'BLOCKED')
        self.assertNotEqual(blk_data['best_route_index'], 0)
        self.assertIn('Recommended next best route', blk_data['fallback_suggestion'])

        # Simulated external provider failure gracefully falls back to A*
        with patch('app.transport._fetch_live_provider_routes', side_effect=RuntimeError('API timeout')):
            fb = plan_routes_with_live_fallback('Pune', 'Mumbai', 18.51, 73.83, 19.00, 72.84)
            self.assertEqual(fb['data_source'], 'A_STAR_FALLBACK')
            self.assertIn('fell back', fb['provider_note'])

    def test_05_transport_lifecycle_gps_and_role_privacy(self):
        # Create approved & admin-verified match cleanly through workflow
        m = Match(
            donor_id=self.donor_avail.id,
            recipient_id=self.recipient.id,
            score=89.5, ml_score=88.0, confidence=91.0, priority_score=85.0,
            risk_level='LOW', status='Recommended', workflow_state='DOCTOR_PENDING'
        )
        db.session.add(m)
        db.session.commit()

        # Verify pending recipient so we can inspect privacy-filtered dashboard/API safely
        rp = UserProfile.query.filter_by(user_id=self.rec_pending_user.id).first()
        dp = UserProfile.query.filter_by(user_id=self.donor_pending_user.id).first()
        # Link donor_avail to a dedicated verified donor user
        donor_avail_user = User(name='Available Donor', email='avail_donor@test.ai', password=generate_password_hash('pass1234'), role='Donor')
        db.session.add(donor_avail_user)
        db.session.flush()
        db.session.add(UserProfile(user_id=donor_avail_user.id, donor_id=self.donor_avail.id, verification_status='Verified', account_status='Active'))
        rp.verification_status = 'Verified'
        dp.verification_status = 'Verified'
        db.session.commit()

        # Route blocked before Admin verification
        self.login('hospital@lifelink.ai', 'hospital123')
        self.client.post(f'/route/{m.id}', data={'source_hospital_id': self.hospital_pune.id, 'dest_hospital_id': self.hospital_mumbai.id})
        self.assertEqual(Transport.query.filter_by(match_id=m.id).count(), 0)

        # Doctor -> Hospital -> Admin verification
        self.login('doctor@lifelink.ai', 'doctor123')
        self.client.post(f'/approve/{m.id}', data={'reason': 'Medically compatible', 'reports_verified': '1'})
        self.login('hospital@lifelink.ai', 'hospital123')
        self.client.post(f'/approve/{m.id}', data={'reason': 'Hospital theater ready'})
        self.login('admin@lifelink.ai', 'admin123')
        self.client.post(f'/admin/verify-case/{m.id}', data={'reason': 'Verified'})

        # Assign route with verified hospitals
        self.login('hospital@lifelink.ai', 'hospital123')
        self.client.post(f'/route/{m.id}', data={
            'source_hospital_id': self.hospital_pune.id,
            'dest_hospital_id': self.hospital_mumbai.id,
            'traffic': 'LOW',
            'mode': 'EMERGENCY_GROUND',
            'vehicle_id': 'MH-12-AMB-108',
            'driver_name': 'R. Kulkarni'
        })
        t = Transport.query.filter_by(match_id=m.id).first()
        self.assertIsNotNone(t)
        self.assertEqual(t.gps_source, 'NOT_STARTED')

        # Switch alternative route
        self.client.post(f'/transport/{t.id}/select-route', data={'route_index': 1, 'traffic': 'MEDIUM'})
        db.session.refresh(t)
        self.assertEqual(t.selected_route_index, 1)

        # Invalid GPS rejected (never fake coords)
        self.assertIsNone(validate_gps_coordinates(0, 0))
        bad_gps = self.client.post(f'/api/transport/{t.id}/gps', json={'lat': 0.0, 'lon': 0.0})
        self.assertEqual(bad_gps.status_code, 400)

        # Lifecycle transitions + valid GPS update
        self.client.post(f'/transport/{t.id}/status', data={'status': 'READY_FOR_DISPATCH'})
        self.client.post(f'/transport/{t.id}/status', data={'status': 'IN_TRANSIT'})
        good_gps = self.client.post(f'/api/transport/{t.id}/gps', json={
            'lat': 19.5000, 'lon': 73.3000, 'source': 'LIVE_DEVICE_GPS', 'vehicle_id': 'MH-12-AMB-108'
        })
        self.assertEqual(good_gps.status_code, 200)
        db.session.refresh(t)
        self.assertEqual(t.gps_source, 'LIVE_DEVICE_GPS')
        self.assertGreater(t.progress_pct, 0.0)

        # Delayed -> Delivered confirmation
        self.client.post(f'/transport/{t.id}/status', data={'status': 'DELAYED', 'notes': 'Expressway diversion'})
        self.client.post(f'/transport/{t.id}/status', data={'status': 'DELIVERED', 'notes': 'Handed to surgical team'})
        db.session.refresh(t)
        self.assertEqual(t.status, 'DELIVERED')
        self.assertEqual(t.progress_pct, 100.0)
        self.assertIsNotNone(t.delivered_at)
        self.assertGreaterEqual(TransportEvent.query.filter_by(transport_id=t.id).count(), 5)

        # Role privacy verification on GET /api/transport/<tid>/gps & POST rejection
        # 1. Recipient: NO exact GPS coords, NO donor identity
        self.login('pending_rec@test.ai', 'pass1234')
        self.assertEqual(self.client.post(f'/api/transport/{t.id}/gps', json={'lat': 18.6, 'lon': 73.9}).status_code, 403)
        rec_gps = self.client.get(f'/api/transport/{t.id}/gps')
        self.assertEqual(rec_gps.status_code, 200)
        rec_json = rec_gps.get_json()['telemetry']
        self.assertNotIn('current_lat', rec_json)
        self.assertNotIn('current_lon', rec_json)
        self.assertNotIn('Available Donor', json.dumps(rec_json))
        self.assertTrue(rec_json['delivery_confirmed'])

        # 2. Donor: NO exact GPS coords, NO recipient identity
        self.login('avail_donor@test.ai', 'pass1234')
        self.assertEqual(self.client.post(f'/api/transport/{t.id}/gps', json={'lat': 18.6, 'lon': 73.9}).status_code, 403)
        don_gps = self.client.get(f'/api/transport/{t.id}/gps')
        self.assertEqual(don_gps.status_code, 200)
        don_json = don_gps.get_json()['telemetry']
        self.assertNotIn('current_lat', don_json)
        self.assertNotIn('current_lon', don_json)
        self.assertNotIn('Pending Recipient', json.dumps(don_json))

        # 3. Admin: overall status without sensitive GPS coords
        self.login('admin@lifelink.ai', 'admin123')
        adm_gps = self.client.get(f'/api/transport/{t.id}/gps').get_json()['telemetry']
        self.assertNotIn('current_lat', adm_gps)
        self.assertNotIn('current_lon', adm_gps)

        # 4. Authorized doctor sees transit progress; unauthorized doctor gets 403
        self.login('doctor@lifelink.ai', 'doctor123')
        self.assertEqual(self.client.get(f'/api/transport/{t.id}/gps').status_code, 200)
        self.assertEqual(self.client.post(f'/api/transport/{t.id}/gps', json={'lat': 18.6, 'lon': 73.9}).status_code, 403)

        self.login('other_doctor@test.ai', 'pass1234')
        self.assertEqual(self.client.get(f'/api/transport/{t.id}/gps').status_code, 403)


if __name__ == '__main__':
    unittest.main()
