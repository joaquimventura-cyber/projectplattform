from django.db import migrations


def carregar(apps, schema_editor):
    from projetos.catalogo import carregar as carregar_catalogo

    carregar_catalogo(apps)


class Migration(migrations.Migration):
    dependencies = [("projetos", "0001_initial")]
    operations = [migrations.RunPython(carregar, migrations.RunPython.noop)]
