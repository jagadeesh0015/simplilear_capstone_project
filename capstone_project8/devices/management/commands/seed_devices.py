from django.core.management.base import BaseCommand
from django.db import transaction

from devices.models import Device

DEVICES = [
    ('RTR-101', 'Cisco Core Router', 'Router', '192.168.60.11', 'Online', 'Chennai'),
    ('RTR-102', 'Branch Router', 'Router', '192.168.60.12', 'Offline', 'Bengaluru'),
    ('RTR-103', 'Office Router', 'Router', '192.168.60.13', 'Online', 'Hyderabad'),
    ('RTR-104', 'Edge Router', 'Router', '192.168.60.14', 'Online', 'Coimbatore'),
    ('RTR-105', 'Lab Router', 'Router', '192.168.60.15', 'Offline', 'Mumbai'),
    ('SW-101', 'Cisco Edge Switch', 'Switch', '10.20.60.21', 'Online', 'Chennai'),
    ('SW-102', 'Floor Switch', 'Switch', '10.20.60.22', 'Online', 'Bengaluru'),
    ('SW-103', 'Branch Switch', 'Switch', '10.20.60.23', 'Offline', 'Hyderabad'),
    ('SW-104', 'Lab Switch', 'Switch', '10.20.60.24', 'Online', 'Coimbatore'),
    ('SW-105', 'Access Switch', 'Switch', '10.20.60.25', 'Online', 'Mumbai'),
    ('SRV-101', 'Application Server', 'Server', '172.16.60.31', 'Online', 'Chennai'),
    ('SRV-102', 'Database Server', 'Server', '172.16.60.32', 'Online', 'Bengaluru'),
    ('SRV-103', 'Backup Server', 'Server', '172.16.60.33', 'Offline', 'Hyderabad'),
    ('SRV-104', 'File Server', 'Server', '172.16.60.34', 'Online', 'Coimbatore'),
    ('SRV-105', 'Monitoring Server', 'Server', '172.16.60.35', 'Online', 'Mumbai'),
]


class Command(BaseCommand):
    help = 'Add 15 demo devices without changing existing records.'

    @transaction.atomic
    def handle(self, *args, **options):
        created_count = 0
        for device_id, name, device_type, ip_address, status, location in DEVICES:
            _, created = Device.objects.get_or_create(device_id=device_id, defaults={
                'device_name': name,
                'device_type': device_type,
                'ip_address': ip_address,
                'status': status,
                'location': location,
            })
            created_count += int(created)
        self.stdout.write(
            f'Created: {created_count}; existing: {len(DEVICES) - created_count}; '
            f'current total: {Device.objects.count()}'
        )