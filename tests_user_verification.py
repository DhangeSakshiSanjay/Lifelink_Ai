import io
import os
import tempfile
import unittest

from app import create_app
from app.models import (
    db, User, UserProfile, Donor, Recipient, Match,
    DonationRequest, Notification, AuditLog, SecurityEvent
)


class AdminUserVerificationTests(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.app = create_app({
            'TESTING': True,
            'SQLALCHEMY_DATABASE_URI': 'sqlite:///:memory:',
            'ENABLE_RATE_LIMIT_IN_TESTS': False,
            'PRIVATE_UPLOAD_FOLDER': self.tmp_dir.name,
        })
        self.ctx = self.app.app_context()
        self.ctx.push()
        self.client = self.app.test_client()

        self.admin = User.query.filter_by(email='admin@lifelink.ai').first()
        self.seeded_doctor = User.query.filter_by(email='doctor@lifelink.ai').first()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.ctx.pop()
        self.tmp_dir.cleanup()

    def login(self, email, password):
        return self.client.post('/login', data={'email': email, 'password': password}, follow_redirects=True)

    def logout(self):
        return self.client.get('/logout', follow_redirects=True)

    def _register_donor(self, email='new_donor@test.ai', gov_id='AADHAR-9876543210'):
        return self.client.post('/register', data={
            'name': 'Rohan Donor',
            'email': email,
            'password': 'Password123!',
            'role': 'Donor',
            'phone': '9876543210',
            'government_id': gov_id,
            'address': '12 MG Road, Pune',
            'location': 'Pune',
            'organ': 'Kidney',
            'blood_group': 'O+',
            'age': '32',
            'weight': '70',
            'organ_health_score': '92',
            'medical_approval': 'Approved',
            'organ_condition_alert': 'Normal',
            'hla_match': '88',
            'antibodies': '10',
            'medical_history': '0',
            'harvest_hours': '4',
            'identity_document': (io.BytesIO(b'%PDF-1.4 donor gov id sample'), 'donor_aadhar.pdf'),
        }, content_type='multipart/form-data', follow_redirects=True)

    def _register_recipient(self, email='new_rec@test.ai', gov_id='PAN-1234567890'):
        return self.client.post('/register', data={
            'name': 'Meera Recipient',
            'email': email,
            'password': 'Password123!',
            'role': 'Recipient',
            'phone': '9123456789',
            'government_id': gov_id,
            'address': '45 FC Road, Pune',
            'location': 'Pune',
            'organ': 'Kidney',
            'blood_group': 'O+',
            'age': '34',
            'weight': '62',
            'bmi': '22.4',
            'urgency': 'High',
            'diagnosis_result': 'CKD Stage 5',
            'biological_markers': '6.5',
            'waiting_days': '180',
            'medical_history': '1',
            'identity_document': (io.BytesIO(b'\x89PNG\r\n\x1a\nfake_png_id'), 'rec_id.png'),
        }, content_type='multipart/form-data', follow_redirects=True)

    def _register_doctor(self, email='new_doc@test.ai', gov_id='MCI-REG-778899'):
        return self.client.post('/register', data={
            'name': 'Dr. Kavita Kulkarni',
            'email': email,
            'password': 'Password123!',
            'role': 'Doctor',
            'phone': '9988776655',
            'government_id': gov_id,
            'address': 'Parel, Mumbai',
            'hospital': 'KEM Hospital',
            'hospital_registration': 'MMC-2026-4455',
            'specialization': 'Cardiothoracic & Transplant Surgery',
            'qualifications': 'MBBS, MS, MCh (CTVS)',
            'doctor_certificate': (io.BytesIO(b'%PDF-1.4 doctor registration cert'), 'mci_cert.pdf'),
        }, content_type='multipart/form-data', follow_redirects=True)

    def test_01_registration_stores_verification_docs_privately_for_all_three_roles(self):
        r1 = self._register_donor()
        self.assertEqual(r1.status_code, 200)
        r2 = self._register_recipient()
        self.assertEqual(r2.status_code, 200)
        r3 = self._register_doctor()
        self.assertEqual(r3.status_code, 200)

        donor_u = User.query.filter_by(email='new_donor@test.ai').first()
        rec_u = User.query.filter_by(email='new_rec@test.ai').first()
        doc_u = User.query.filter_by(email='new_doc@test.ai').first()

        self.assertIsNotNone(donor_u)
        self.assertIsNotNone(rec_u)
        self.assertIsNotNone(doc_u)

        self.assertEqual(donor_u.profile.verification_status, 'Pending')
        self.assertEqual(rec_u.profile.verification_status, 'Pending')
        self.assertEqual(doc_u.profile.verification_status, 'Pending')

        self.assertTrue(donor_u.profile.identity_document_file)
        self.assertTrue(rec_u.profile.identity_document_file)
        self.assertEqual(doc_u.profile.specialization, 'Cardiothoracic & Transplant Surgery')
        self.assertEqual(doc_u.profile.qualifications, 'MBBS, MS, MCh (CTVS)')
        self.assertTrue(doc_u.profile.professional_certificate_file)

        # Files must live in private directory, NOT under app/static/
        for fname in (
            donor_u.profile.identity_document_file,
            rec_u.profile.identity_document_file,
            doc_u.profile.professional_certificate_file,
        ):
            self.assertTrue(os.path.exists(os.path.join(self.tmp_dir.name, fname)))
            static_path = os.path.join(self.app.static_folder, 'uploads', fname)
            self.assertFalse(os.path.exists(static_path))

    def test_02_private_document_rbac_and_masking(self):
        self._register_donor(gov_id='AADHAR-9876543210')
        self._register_doctor(gov_id='MCI-REG-778899')
        donor_u = User.query.filter_by(email='new_donor@test.ai').first()
        doc_u = User.query.filter_by(email='new_doc@test.ai').first()

        # Unauthenticated blocked (redirects to login)
        unauth = self.client.get(f'/verification-documents/{donor_u.id}/identity')
        self.assertEqual(unauth.status_code, 302)

        # Another user (doctor) cannot access donor's private ID document
        self.login('new_doc@test.ai', 'Password123!')
        forbidden = self.client.get(f'/verification-documents/{donor_u.id}/identity')
        self.assertEqual(forbidden.status_code, 403)
        # Owner doctor CAN access own certificate
        own_doc = self.client.get(f'/verification-documents/{doc_u.id}/certificate')
        self.assertEqual(own_doc.status_code, 200)
        self.assertEqual(own_doc.headers.get('X-Content-Type-Options'), 'nosniff')
        self.assertEqual(own_doc.headers.get('Cache-Control'), 'no-store')
        own_doc.close()
        self.logout()

        # Admin CAN view security page, verification details page, and both private docs
        self.login('admin@lifelink.ai', 'admin123')
        sec_html = self.client.get('/security').data.decode('utf-8')
        self.assertIn(f'/security/user/{donor_u.id}/verification', sec_html)
        self.assertIn(f'/security/user/{doc_u.id}/verification', sec_html)
        # Sensitive government IDs must be masked on /security and /verification details
        self.assertNotIn('AADHAR-9876543210', sec_html)
        self.assertIn('3210', sec_html)

        donor_detail = self.client.get(f'/security/user/{donor_u.id}/verification').data.decode('utf-8')
        self.assertIn('Rohan Donor', donor_detail)
        self.assertIn('3210', donor_detail)
        self.assertNotIn('AADHAR-9876543210', donor_detail)
        self.assertIn(f'/verification-documents/{donor_u.id}/identity', donor_detail)

        doc_detail = self.client.get(f'/security/user/{doc_u.id}/verification').data.decode('utf-8')
        self.assertIn('Cardiothoracic &amp; Transplant Surgery', doc_detail)
        self.assertIn('MBBS, MS, MCh (CTVS)', doc_detail)
        self.assertIn('4455', doc_detail)
        self.assertNotIn('MMC-2026-4455', doc_detail)
        self.assertNotIn('MCI-REG-778899', doc_detail)
        self.assertIn(f'/verification-documents/{doc_u.id}/certificate', doc_detail)

        admin_view_doc = self.client.get(f'/verification-documents/{donor_u.id}/identity')
        self.assertEqual(admin_view_doc.status_code, 200)
        admin_view_doc.close()

        # Audit logs recorded for viewing verification details & document
        view_log = AuditLog.query.filter_by(entity='User', entity_id=donor_u.id, action='Verification document viewed').first()
        self.assertIsNotNone(view_log)

    def test_03_unverified_accounts_blocked_from_protected_workflows(self):
        self._register_donor()
        self._register_recipient()
        self._register_doctor()

        donor_u = User.query.filter_by(email='new_donor@test.ai').first()
        rec_u = User.query.filter_by(email='new_rec@test.ai').first()
        donor_rec = db.session.get(Donor, donor_u.profile.donor_id)
        rec_rec = db.session.get(Recipient, rec_u.profile.recipient_id)

        # Make a pre-existing Match and DonationRequest to test Doctor & Donor action blocks
        match = Match(
            donor_id=donor_rec.id,
            recipient_id=rec_rec.id,
            score=85.0,
            status='Recommended',
            workflow_state='DOCTOR_PENDING',
        )
        db.session.add(match)
        req = DonationRequest(
            recipient_id=rec_rec.id,
            donor_id=donor_rec.id,
            organ='Kidney',
            status='REQUESTED',
        )
        db.session.add(req)
        db.session.commit()

        # 1) Unverified Recipient blocked from sending request
        self.login('new_rec@test.ai', 'Password123!')
        r_resp = self.client.post('/patient/send-request', data={'donor_id': donor_rec.id})
        self.assertEqual(r_resp.status_code, 403)
        self.logout()

        # 2) Unverified Donor blocked from responding / marking organ available
        self.login('new_donor@test.ai', 'Password123!')
        d_resp1 = self.client.post(f'/donor/request/{req.id}/respond', data={'decision': 'ACCEPTED'})
        d_resp2 = self.client.post(f'/donor/request/{req.id}/mark-available')
        self.assertEqual(d_resp1.status_code, 403)
        self.assertEqual(d_resp2.status_code, 403)
        self.logout()

        # 3) Unverified Doctor blocked from matching, approvals, shap, approve/reject
        self.login('new_doc@test.ai', 'Password123!')
        for path in ('/matching', '/approvals', '/shap-dashboard'):
            self.assertEqual(self.client.get(path).status_code, 403)
        self.assertEqual(self.client.post(f'/approve/{match.id}', data={'remarks': 'test'}).status_code, 403)
        self.assertEqual(self.client.post(f'/reject/{match.id}', data={'remarks': 'test'}).status_code, 403)
        self.logout()

    def test_04_admin_decisions_resubmission_approval_audit_and_unlock(self):
        self._register_donor()
        self._register_recipient()
        self._register_doctor()

        donor_u = User.query.filter_by(email='new_donor@test.ai').first()
        rec_u = User.query.filter_by(email='new_rec@test.ai').first()
        doc_u = User.query.filter_by(email='new_doc@test.ai').first()

        # Admin attempts Reject without valid reason -> must NOT reject
        self.login('admin@lifelink.ai', 'admin123')
        bad_rej = self.client.post(f'/security/user/{doc_u.id}/verification/decision', data={
            'decision': 'REJECT',
            'remarks': 'no',
        }, follow_redirects=True)
        self.assertEqual(bad_rej.status_code, 200)
        self.assertEqual(UserProfile.query.filter_by(user_id=doc_u.id).first().verification_status, 'Pending')

        # Admin requests resubmission on Doctor with valid reason
        req_resub = self.client.post(f'/security/user/{doc_u.id}/verification/decision', data={
            'decision': 'REQUEST_RESUBMISSION',
            'remarks': 'Certificate scan is blurred; upload a clearer MMC registration PDF.',
        }, follow_redirects=True)
        self.assertEqual(req_resub.status_code, 200)
        doc_prof = UserProfile.query.filter_by(user_id=doc_u.id).first()
        self.assertEqual(doc_prof.verification_status, 'Resubmission Required')
        self.assertEqual(doc_prof.verification_decision, 'REQUEST_RESUBMISSION')
        self.assertEqual(doc_prof.verified_by, self.admin.id)
        self.assertIsNotNone(doc_prof.verified_at)
        self.assertIn('blurred', doc_prof.verification_remarks)

        # Doctor notified & audit/security events created
        notif = Notification.query.filter_by(user_id=doc_u.id, category='VERIFICATION_RESUBMISSION').first()
        self.assertIsNotNone(notif)
        self.assertIsNotNone(AuditLog.query.filter_by(entity='User', entity_id=doc_u.id, action='User verification request_resubmission').first())
        self.assertIsNotNone(SecurityEvent.query.filter_by(user_id=doc_u.id, event_type='Verification request_resubmission').first())

        # Admin rejects Recipient with reason
        self.client.post(f'/security/user/{rec_u.id}/verification/decision', data={
            'decision': 'REJECT',
            'remarks': 'Government ID number does not match PAN document.',
        }, follow_redirects=True)
        rec_prof = UserProfile.query.filter_by(user_id=rec_u.id).first()
        self.assertEqual(rec_prof.verification_status, 'Rejected')
        self.assertIsNotNone(Notification.query.filter_by(user_id=rec_u.id, category='VERIFICATION_REJECTED').first())
        self.logout()

        # Doctor resubmits certificate via /profile -> status moves back to Pending (still restricted)
        self.login('new_doc@test.ai', 'Password123!')
        prof_resp = self.client.post('/profile', data={
            'name': 'Dr. Kavita Kulkarni',
            'phone': '9988776655',
            'city': 'Mumbai',
            'hospital': 'KEM Hospital',
            'hospital_registration': 'MMC-2026-4455',
            'specialization': 'Cardiothoracic & Transplant Surgery',
            'qualifications': 'MBBS, MS, MCh (CTVS)',
            'doctor_certificate': (io.BytesIO(b'%PDF-1.4 clear mci cert v2'), 'mci_cert_v2.pdf'),
        }, content_type='multipart/form-data', follow_redirects=True)
        self.assertEqual(prof_resp.status_code, 200)
        self.assertEqual(UserProfile.query.filter_by(user_id=doc_u.id).first().verification_status, 'Pending')
        self.assertEqual(self.client.get('/approvals').status_code, 403)
        self.logout()

        # Admin approves Donor, Recipient (re-reviewed), and Doctor
        self.login('admin@lifelink.ai', 'admin123')
        for u in (donor_u, rec_u, doc_u):
            resp = self.client.post(f'/security/user/{u.id}/verification/decision', data={
                'decision': 'APPROVE',
                'remarks': 'Identity and credentials verified cleanly.',
            }, follow_redirects=True)
            self.assertEqual(resp.status_code, 200)
            p = UserProfile.query.filter_by(user_id=u.id).first()
            self.assertEqual(p.verification_status, 'Verified')
            self.assertEqual(p.verification_decision, 'APPROVE')
        self.logout()

        # Now all 3 verified roles can access their protected workflows
        donor_rec = db.session.get(Donor, donor_u.profile.donor_id)
        rec_rec = db.session.get(Recipient, rec_u.profile.recipient_id)

        # Verified Recipient sends request
        self.login('new_rec@test.ai', 'Password123!')
        send_r = self.client.post('/patient/send-request', data={'donor_id': donor_rec.id}, follow_redirects=True)
        self.assertEqual(send_r.status_code, 200)
        created_req = DonationRequest.query.filter_by(recipient_id=rec_rec.id, donor_id=donor_rec.id).first()
        self.assertIsNotNone(created_req)
        self.logout()

        # Verified Donor accepts and marks organ available
        self.login('new_donor@test.ai', 'Password123!')
        acc_r = self.client.post(f'/donor/request/{created_req.id}/respond', data={'decision': 'ACCEPTED'}, follow_redirects=True)
        self.assertEqual(acc_r.status_code, 200)
        avail_r = self.client.post(f'/donor/request/{created_req.id}/mark-available', follow_redirects=True)
        self.assertEqual(avail_r.status_code, 200)
        self.assertEqual(DonationRequest.query.get(created_req.id).status, 'ORGAN_AVAILABLE')
        self.logout()

        # Verified Doctor accesses approvals & retains medical match approval authority
        match = Match(
            donor_id=donor_rec.id,
            recipient_id=rec_rec.id,
            score=91.0,
            status='Recommended',
            workflow_state='DOCTOR_PENDING',
        )
        db.session.add(match)
        db.session.commit()

        self.login('new_doc@test.ai', 'Password123!')
        self.assertEqual(self.client.get('/matching').status_code, 200)
        self.assertEqual(self.client.get('/approvals').status_code, 200)
        app_r = self.client.post(f'/approve/{match.id}', data={'reason': 'Medically cleared', 'reports_verified': 'on'}, follow_redirects=True)
        self.assertEqual(app_r.status_code, 200)
        self.assertEqual(db.session.get(Match, match.id).status, 'Doctor Approved')

    def test_05_both_donor_and_recipient_must_be_verified_for_requests_and_matching(self):
        self._register_donor()
        self._register_recipient()
        self._register_doctor()

        donor_u = User.query.filter_by(email='new_donor@test.ai').first()
        rec_u = User.query.filter_by(email='new_rec@test.ai').first()
        doc_u = User.query.filter_by(email='new_doc@test.ai').first()
        donor_rec = db.session.get(Donor, donor_u.profile.donor_id)
        rec_rec = db.session.get(Recipient, rec_u.profile.recipient_id)

        # No DONOR_AVAILABLE notifications emitted before donor is verified
        self.assertIsNone(Notification.query.filter_by(user_id=rec_u.id, category='DONOR_AVAILABLE').first())

        # Admin verifies ONLY Recipient and Doctor, leaving Donor Pending
        self.login('admin@lifelink.ai', 'admin123')
        for u in (rec_u, doc_u):
            self.client.post(f'/security/user/{u.id}/verification/decision', data={
                'decision': 'APPROVE',
                'remarks': 'Verified account.',
            }, follow_redirects=True)
        self.logout()

        # Verified Recipient CANNOT request the unverified Donor
        self.login('new_rec@test.ai', 'Password123!')
        rec_dash = self.client.get('/dashboard').data.decode('utf-8')
        self.assertIn('Donor Pending Admin Verification', rec_dash)
        self.assertIn('Donor Unverified', rec_dash)

        blocked_send = self.client.post('/patient/send-request', data={'donor_id': donor_rec.id}, follow_redirects=True)
        self.assertEqual(blocked_send.status_code, 200)
        self.assertIn('pending administrator identity verification', blocked_send.data.decode('utf-8'))
        self.assertEqual(DonationRequest.query.filter_by(recipient_id=rec_rec.id, donor_id=donor_rec.id).count(), 0)
        self.logout()

        # Verified Doctor CANNOT match an unverified Donor with the Recipient
        self.login('new_doc@test.ai', 'Password123!')
        match_block = self.client.post(f'/match/{donor_rec.id}/{rec_rec.id}', follow_redirects=True)
        self.assertEqual(match_block.status_code, 200)
        self.assertIn('must be verified by an administrator', match_block.data.decode('utf-8'))
        self.assertEqual(Match.query.filter_by(donor_id=donor_rec.id, recipient_id=rec_rec.id).count(), 0)
        self.logout()

        # Now Admin verifies the Donor too
        self.login('admin@lifelink.ai', 'admin123')
        self.client.post(f'/security/user/{donor_u.id}/verification/decision', data={
            'decision': 'APPROVE',
            'remarks': 'Donor identity verified.',
        }, follow_redirects=True)
        self.logout()

        # Recipient now receives donor availability notification and CAN send request + proceed
        self.assertIsNotNone(Notification.query.filter_by(user_id=rec_u.id, category='DONOR_AVAILABLE').first())
        self.login('new_rec@test.ai', 'Password123!')
        ok_send = self.client.post('/patient/send-request', data={'donor_id': donor_rec.id}, follow_redirects=True)
        self.assertEqual(ok_send.status_code, 200)
        self.assertEqual(DonationRequest.query.filter_by(recipient_id=rec_rec.id, donor_id=donor_rec.id).count(), 1)
        self.logout()

        # Verified Doctor CAN create & approve match now that all accounts are verified
        self.login('new_doc@test.ai', 'Password123!')
        ok_match = self.client.post(f'/match/{donor_rec.id}/{rec_rec.id}', follow_redirects=True)
        self.assertEqual(ok_match.status_code, 200)
        created_match = Match.query.filter_by(donor_id=donor_rec.id, recipient_id=rec_rec.id).first()
        self.assertIsNotNone(created_match)


if __name__ == '__main__':
    unittest.main()
