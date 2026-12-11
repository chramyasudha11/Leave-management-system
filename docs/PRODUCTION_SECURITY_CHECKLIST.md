# Production Security and Deployment Checklist

This guide records the minimum operational checks for deploying the Flask leave-management application.

## Configuration

Set configuration through the deployment environment rather than committing secrets:

- `SECRET_KEY`: provide a long, randomly generated secret unique to each environment. Replace the development fallback before exposing the application.
- `DATABASE_PATH`: point to a persistent, writable location for the SQLite database. Back up this file using the host's supported backup mechanism.
- `SESSION_COOKIE_SECURE`: set to `true` when the application is served exclusively over HTTPS. The application already enables HttpOnly and SameSite=Lax cookie attributes.
- Keep the database, uploaded supporting documents, and backups outside the public static directory.

## Deployment checks

1. Install the pinned project dependencies in an isolated virtual environment.
2. Configure the environment variables above and verify the application can write to its database directory.
3. Serve the application behind a production WSGI server and an HTTPS-terminating reverse proxy; do not use Flask's development server for production traffic.
4. Restrict database and document storage permissions to the application service account.
5. Confirm that authentication-protected pages and file downloads reject unauthenticated and out-of-scope users.
6. Run the automated test suite before deployment and after configuration changes.
7. Verify backups can be restored in a non-production environment.

## Operational safeguards

- Never log passwords, session secrets, or document contents.
- Rotate `SECRET_KEY` through a planned deployment when compromise is suspected; existing sessions may become invalid.
- Keep dependencies updated and review security advisories before upgrades.
- Use least-privilege access for administrators, managers, and the application process.
- Record deployment version, backup timestamp, and rollback procedure for each release.

## Smoke checks

After deployment, verify the health endpoint returns HTTP 200 with `{"status":"ok"}`, the sign-in page loads, and a test employee can view only their own leave records. Verify manager and administrator routes using accounts with the corresponding roles.
