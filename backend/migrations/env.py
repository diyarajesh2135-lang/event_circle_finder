from alembic import context

config = context.config
connection = config.attributes.get("connection")
if connection is None:
    raise RuntimeError("Run migrations through app.migrate.upgrade(engine)")

context.configure(connection=connection, target_metadata=None)
with context.begin_transaction():
    context.run_migrations()
