from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("projects", "0009_task_planned_quantity_workpackage_weight")]

    operations = [
        migrations.AddField(
            model_name="task",
            name="progress_note",
            field=models.TextField(blank=True),
        ),
    ]
