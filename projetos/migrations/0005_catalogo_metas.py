from django.db import migrations


def actualizar(apps, schema_editor):
    from projetos.catalogo import carregar, completar_metas

    carregar(apps)
    completar_metas(apps)


class Migration(migrations.Migration):
    dependencies = [("projetos", "0004_alertas_emails_extra")]
    operations = [migrations.RunPython(actualizar, migrations.RunPython.noop)]
