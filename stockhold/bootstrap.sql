\getenv app_password STOCKHOLD_DB_PASSWORD
CREATE ROLE stockhold LOGIN PASSWORD :'app_password';
GRANT USAGE, CREATE ON SCHEMA public TO stockhold;
