from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('core', '0015_contactsettings_links')]
    operations = [
        migrations.CreateModel(
            name='Songbook',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('pdf', models.BinaryField()),
            ],
        ),
    ]
