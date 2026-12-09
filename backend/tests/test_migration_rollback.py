from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.db.migrations.recorder import MigrationRecorder
from django.test import TransactionTestCase


class MigrationRollbackTests(TransactionTestCase):
    reset_sequences = True

    def test_full_migration_graph_reverses_and_reapplies(self):
        initial_applied = set(MigrationRecorder(connection).applied_migrations())
        executor = MigrationExecutor(connection)
        forward_targets = executor.loader.graph.leaf_nodes()
        zero_targets = [
            (app_label, None)
            for app_label, _ in executor.loader.graph.root_nodes()
        ]

        executor.migrate(zero_targets)
        self.assertFalse(MigrationRecorder(connection).applied_migrations())

        executor = MigrationExecutor(connection)
        executor.migrate(forward_targets)
        self.assertEqual(
            set(MigrationRecorder(connection).applied_migrations()),
            initial_applied,
        )
