from django.core.management.base import BaseCommand
from users.models import CustomUser


class Command(BaseCommand):
    help = 'Create default users with different roles for testing'

    def handle(self, *args, **options):
        # Create admin user
        admin, created = CustomUser.objects.get_or_create(
            email='admin@example.com',
            defaults={
                'username': 'admin',
                'role': 'admin',
                'is_staff': True,
                'is_superuser': True,
            }
        )
        if created:
            admin.set_password('admin123')
            admin.save()
            self.stdout.write(self.style.SUCCESS('Admin user created: admin@example.com / admin123'))
        else:
            self.stdout.write(self.style.WARNING('Admin user already exists'))

        # Create manager user
        manager, created = CustomUser.objects.get_or_create(
            email='manager@example.com',
            defaults={
                'username': 'manager',
                'role': 'manager',
            }
        )
        if created:
            manager.set_password('manager123')
            manager.save()
            self.stdout.write(self.style.SUCCESS('Manager user created: manager@example.com / manager123'))
        else:
            self.stdout.write(self.style.WARNING('Manager user already exists'))

        # Create viewer user
        viewer, created = CustomUser.objects.get_or_create(
            email='viewer@example.com',
            defaults={
                'username': 'viewer',
                'role': 'viewer',
            }
        )
        if created:
            viewer.set_password('viewer123')
            viewer.save()
            self.stdout.write(self.style.SUCCESS('Viewer user created: viewer@example.com / viewer123'))
        else:
            self.stdout.write(self.style.WARNING('Viewer user already exists'))

        self.stdout.write(self.style.SUCCESS('\nDefault users created successfully!'))

