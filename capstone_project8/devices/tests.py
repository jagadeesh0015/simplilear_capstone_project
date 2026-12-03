from io import StringIO

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from .admin import DeviceAdmin
from .models import Device


class DeviceModelTests(TestCase):
	def setUp(self):
		self.device = Device.objects.create(
			device_id='RTR-101', device_name='Branch Router', device_type=Device.DeviceType.ROUTER,
			ip_address='192.168.10.1', location='Chennai',
		)

	def test_defaults_and_string(self):
		self.assertEqual(self.device.status, Device.Status.ONLINE)
		self.assertIsNotNone(self.device.created_at)
		self.assertEqual(str(self.device), 'RTR-101 - Branch Router')

	def test_device_id_is_unique(self):
		duplicate = Device(device_id='RTR-101', device_name='Other', device_type=Device.DeviceType.SERVER,
						   ip_address='192.168.10.2', location='Mumbai')
		with self.assertRaises(ValidationError):
			duplicate.full_clean()

	def test_device_type_and_ip_are_validated(self):
		invalid = Device(device_id='BAD-1', device_name='Invalid device', device_type='Desktop',
						 ip_address='not-an-ip', location='Chennai')
		with self.assertRaises(ValidationError) as error:
			invalid.full_clean()
		self.assertIn('device_type', error.exception.message_dict)
		self.assertIn('ip_address', error.exception.message_dict)

	def test_admin_registration_and_list(self):
		self.assertIsInstance(admin.site._registry[Device], DeviceAdmin)
		user = get_user_model().objects.create(username='test-admin', is_staff=True, is_superuser=True)
		self.client.force_login(user)
		response = self.client.get(reverse('admin:devices_device_changelist'))
		self.assertEqual(response.status_code, 200)
		self.assertContains(response, 'Branch Router')
		self.assertEqual(self.client.get(reverse('admin:devices_device_add')).status_code, 200)

	def test_admin_crud_search_and_filters(self):
		user = get_user_model().objects.create(username='test-admin', is_staff=True, is_superuser=True)
		self.client.force_login(user)
		add_url = reverse('admin:devices_device_add')
		fields = {'device_id': 'SW-200', 'device_name': 'Admin Switch', 'device_type': 'Switch',
				  'ip_address': '192.168.10.20', 'status': 'Offline', 'location': 'Mumbai', '_save': 'Save'}
		self.assertEqual(self.client.post(add_url, fields).status_code, 302)
		device = Device.objects.get(device_id='SW-200')
		change_url = reverse('admin:devices_device_change', args=[device.pk])
		fields['device_name'] = 'Updated Switch'
		self.assertEqual(self.client.post(change_url, fields).status_code, 302)
		device.refresh_from_db()
		self.assertEqual(device.device_name, 'Updated Switch')
		list_url = reverse('admin:devices_device_changelist')
		self.assertContains(self.client.get(list_url, {'q': '192.168.10.20'}), 'Updated Switch')
		filtered = self.client.get(list_url, {'device_type__exact': 'Switch', 'status__exact': 'Offline'})
		self.assertContains(filtered, 'Updated Switch')
		self.assertNotContains(filtered, 'Branch Router')
		delete_url = reverse('admin:devices_device_delete', args=[device.pk])
		self.assertEqual(self.client.post(delete_url, {'post': 'yes'}).status_code, 302)
		self.assertFalse(Device.objects.filter(pk=device.pk).exists())


class DeviceViewTests(TestCase):
	def test_empty_dashboard_and_inventory(self):
		response = self.client.get(reverse('devices:dashboard'))
		self.assertEqual(response.context['counts'], {'total': 0, 'online': 0, 'offline': 0, 'locations': 0})
		self.assertContains(self.client.get(reverse('devices:device_list')), 'Your inventory is empty.')
		self.assertContains(response, reverse('admin:devices_device_add'))

	def test_counts_inventory_search_and_filters(self):
		Device.objects.create(device_id='RTR-101', device_name='Branch Router', device_type='Router',
							  ip_address='192.168.10.1', status='Online', location='Chennai')
		Device.objects.create(device_id='SW-102', device_name='Floor Switch', device_type='Switch',
							  ip_address='192.168.10.2', status='Offline', location='Mumbai')
		response = self.client.get(reverse('devices:dashboard'))
		self.assertEqual(response.context['counts'], {'total': 2, 'online': 1, 'offline': 1, 'locations': 2})
		url = reverse('devices:device_list')
		self.assertContains(self.client.get(url), 'Branch Router')
		for search in ('branch', 'RTR-101', '192.168.10.1', 'chennai'):
			filtered = self.client.get(url, {'q': search})
			self.assertContains(filtered, 'Branch Router')
			self.assertNotContains(filtered, 'Floor Switch')
		combined = self.client.get(url, {'device_type': 'Switch', 'status': 'Offline'})
		self.assertContains(combined, 'Floor Switch')
		self.assertNotContains(combined, 'Branch Router')
		self.assertContains(self.client.get(url, {'q': 'not found'}), 'No devices match your filters.')


class SeedDeviceTests(TestCase):
	def test_seed_counts_and_idempotency(self):
		first = StringIO()
		second = StringIO()
		call_command('seed_devices', stdout=first)
		call_command('seed_devices', stdout=second)
		self.assertIn('Created: 15; existing: 0; current total: 15', first.getvalue())
		self.assertIn('Created: 0; existing: 15; current total: 15', second.getvalue())
		self.assertEqual(Device.objects.filter(status=Device.Status.ONLINE).count(), 11)
		self.assertEqual(Device.objects.filter(status=Device.Status.OFFLINE).count(), 4)
		self.assertEqual(Device.objects.values('location').distinct().count(), 5)
		for device_type in Device.DeviceType.values:
			self.assertEqual(Device.objects.filter(device_type=device_type).count(), 5)
		for device in Device.objects.all():
			device.full_clean()
		dashboard = self.client.get(reverse('devices:dashboard'))
		self.assertEqual(dashboard.context['counts'], {'total': 15, 'online': 11, 'offline': 4, 'locations': 5})

	def test_seed_preserves_existing_device(self):
		existing = Device.objects.create(device_id='RTR-101', device_name='My Router', device_type='Server',
										 ip_address='10.1.1.1', status='Offline', location='My Location')
		output = StringIO()
		call_command('seed_devices', stdout=output)
		existing.refresh_from_db()
		self.assertIn('Created: 14; existing: 1; current total: 15', output.getvalue())
		self.assertEqual((existing.device_name, existing.device_type, existing.ip_address, existing.status, existing.location),
						 ('My Router', 'Server', '10.1.1.1', 'Offline', 'My Location'))
