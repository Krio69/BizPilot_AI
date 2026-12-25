from unittest.mock import patch
from decimal import Decimal
from io import BytesIO
from django.test import TestCase
from django.contrib.auth.models import User
from rest_framework.test import APIClient
from openpyxl import Workbook
from .models import Business,Expense,ReferenceRecord
from .finance import calculate
class PrototypeTests(TestCase):
 def setUp(self):
  self.a=User.objects.create_user('owner1',password='safe-Pass-123');self.b=User.objects.create_user('owner2',password='safe-Pass-123');self.admin=User.objects.create_superuser('admin1','admin@example.org','safe-Pass-123');self.business=Business.objects.create(owner=self.a,name='My local shop');self.client=APIClient();self.client.force_authenticate(self.a)
 def test_ownership(self):
  self.assertEqual(self.client.get('/api/businesses/').data['count'],1)
  self.client.force_authenticate(self.b);self.assertEqual(self.client.get(f'/api/businesses/{self.business.pk}/').status_code,404)
  self.assertIn(self.client.post('/api/expenses/',{'business':self.business.pk,'name':'Forbidden','category':'Startup','minimum':10,'maximum':10}).status_code,[403])
 def test_registration_and_token(self):
  self.client.force_authenticate(None)
  result=self.client.post('/api/auth/register/',{'username':'newone','password':'goodPassword123','role':'owner','accept_terms':True});self.assertEqual(result.status_code,201)
  self.assertTrue(User.objects.get(username='newone').check_password('goodPassword123'))
  self.assertEqual(self.client.post('/api/auth/login/',{'username':'newone','password':'goodPassword123'}).status_code,200)
 def test_finance(self):
  Expense.objects.create(business=self.business,name='Equipment',type='startup',category='Assets',minimum=100,maximum=200,quantity=2)
  Expense.objects.create(business=self.business,name='Marketing',type='monthly',category='Marketing',minimum=10,maximum=20,quantity=1)
  n=calculate(self.business);self.assertEqual(n['startup_min'],Decimal(200));self.assertEqual(n['startup_max'],Decimal(400));self.assertEqual(n['monthly_max'],Decimal(20));self.assertIsNone(n['break_even_revenue'])
 def test_import_preview_and_approval(self):
  book=Workbook();s=book.active;s.title='Registration_fees';s.append(['Requirement name','Fee','Authority','Source URL']);s.append(['Placeholder requirement',120,'Placeholder authority','https://example.org/source']);out=BytesIO();book.save(out);out.seek(0);out.name='test.xlsx'
  self.assertEqual(self.client.post('/api/admin/import/',{'file':out,'commit':'false'},format='multipart').status_code,403)
  self.client.force_authenticate(self.admin);out.seek(0);res=self.client.post('/api/admin/import/',{'file':out,'commit':'false'},format='multipart');self.assertEqual(res.status_code,200,str(res.data));self.assertEqual(res.data['total'],1)
  out.seek(0);res=self.client.post('/api/admin/import/',{'file':out,'commit':'true'},format='multipart');self.assertEqual(res.status_code,200,str(res.data))
  record=ReferenceRecord.objects.get();self.assertEqual(record.status,'Pending Review')
  self.client.force_authenticate(self.a);self.assertEqual(self.client.get('/api/references/').data['count'],0)
  self.client.force_authenticate(self.admin);r=self.client.post(f'/api/admin/review/{record.id}/',{'status':'Approved'});self.assertEqual(r.status_code,200,str(r.data))
  self.client.force_authenticate(self.a);self.assertEqual(self.client.get('/api/references/').data['count'],1)
 def test_plan_pdf_and_ai_fallback(self):
    # Test business plan generation
    response = self.client.post(
        f'/api/businesses/{self.business.pk}/generate-plan/'
    )
    self.assertEqual(response.status_code, 200)

    # Test PDF export
    response = self.client.get(
        f'/api/businesses/{self.business.pk}/plan.pdf'
    )
    self.assertEqual(response.status_code, 200)

    # Simulate Gemini API key not being configured
    with patch.dict('os.environ', {'GEMINI_API_KEY': ''}):
        response = self.client.post(
            f'/api/businesses/{self.business.pk}/advisor/',
            {'question': 'How to grow?'}
        )

    self.assertEqual(response.status_code, 200)
    self.assertEqual(response.data['configured'], False)
