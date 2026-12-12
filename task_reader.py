"""Read-only DB-API task reader; credentials and connection supplied by ECO."""
import uuid

SQL = """SELECT id, target_project, repository, status, requires_owner_decision,
base_sha, lease_owner, lease_token, lease_expires_at,
(payload->'allow_repository_changes') = 'true'::jsonb AS allowed
FROM ecosystem.tasks WHERE id = %s"""

def reader(connect):
    """Use a fresh dedicated connection with a least-privilege read-only role.
    No service key, connection string, or task content is logged or retained.
    """
    def read(task_id):
        task_id = str(uuid.UUID(task_id))
        conn = connect()
        try:
            with conn.cursor() as cur:
                cur.execute("SET TRANSACTION READ ONLY")
                cur.execute(SQL, (task_id,))
                row = cur.fetchone()
            if row is None:
                return None
            return dict(id=str(row[0]),target_project=row[1],repository=row[2],
                        status=row[3],requires_owner_decision=row[4],base_sha=row[5],
                        lease_owner=row[6],lease_token=str(row[7]),
                        lease_expires_at=row[8].isoformat() if row[8] else None,
                        payload={'allow_repository_changes':row[9] is True})
        finally:
            try: conn.rollback()
            finally: conn.close()
    return read
