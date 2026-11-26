from django.db import migrations


def create_leader_group(apps, schema_editor):
    Group = apps.get_model('auth', 'Group')
    Group.objects.using(schema_editor.connection.alias).get_or_create(name='Lider')


class Migration(migrations.Migration):
    dependencies = [
        ('auth', '0012_alter_user_first_name_max_length'),
        ('core', '0013_navigationtab_songs'),
    ]
    operations = [migrations.RunPython(create_leader_group, migrations.RunPython.noop)]
