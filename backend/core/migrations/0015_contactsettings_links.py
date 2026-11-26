from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('core', '0014_lider_group')]
    operations = [
        migrations.AddField(
            model_name='contactsettings',
            name='links',
            field=models.JSONField(blank=True, default=list),
        ),
    ]
