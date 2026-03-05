#!/bin/bash
set -e

# إنشاء قاعدة البيانات والمستخدم
psql -v ON_ERROR_STOP=1 --username postgres <<-EOSQL
    -- إنشاء المستخدم إذا لم يكن موجوداً
    DO \$\$
    BEGIN
        IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = '$APP_USER') THEN
            CREATE ROLE $APP_USER LOGIN PASSWORD '$APP_PASSWORD';
        END IF;
    END
    \$\$;

    -- إنشاء قاعدة البيانات إذا لم تكن موجودة
    SELECT 'CREATE DATABASE $POSTGRES_DB'
    WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = '$POSTGRES_DB')\gexec

    -- منح الصلاحيات
    GRANT ALL PRIVILEGES ON DATABASE $POSTGRES_DB TO $APP_USER;
EOSQL
