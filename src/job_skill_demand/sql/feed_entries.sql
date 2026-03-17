WITH filtered_entries AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY uuid
            ORDER BY sist_endret DESC
        ) AS row_number
    FROM bronze.feed_entries_and_ad_content
    WHERE status = 'ACTIVE'
),
entries_with_inactive AS (
    SELECT
        fe.*,
        ie.sist_endret AS when_inactive
    FROM filtered_entries fe
    LEFT JOIN bronze.feed_entry_inactive_events ie ON fe.uuid = ie.uuid
    WHERE fe.row_number = 1
)

INSERT INTO silver.feed_entries (
    uuid,
    sist_endret,
    status,
    published,
    expires,
    when_inactive,
    updated,
    title,
    description,
    sourceurl,
    source,
    application_url,
    application_due,
    jobtitle,
    link,
    employer_homepage,
    employer_orgnr,
    employer_description,
    employer_name,
    engagementtype,
    extent,
    starttime,
    positioncount,
    sector
)
SELECT
    uuid,
    sist_endret,
    status,
    ad_content_published AS published,
    ad_content_expires AS expires,
    when_inactive,
    ad_content_updated AS updated,
    ad_content_title AS title,
    ad_content_description AS description,
    ad_content_sourceurl AS sourceurl,
    ad_content_source AS source,
    ad_content_application_url AS application_url,
    ad_content_application_due AS application_due,
    ad_content_jobtitle AS jobtitle,
    ad_content_link AS link,
    ad_content_employer_homepage AS employer_homepage,
    ad_content_employer_orgnr AS employer_orgnr,
    ad_content_employer_description AS employer_description,
    ad_content_employer_name AS employer_name,
    ad_content_engagementtype AS engagementtype,
    ad_content_extent AS extent,
    ad_content_starttime AS starttime,
    COALESCE(CAST(ad_content_positioncount AS INT), 0) AS positioncount,
    ad_content_sector AS sector

FROM entries_with_inactive

ON CONFLICT (uuid) DO UPDATE SET
    sist_endret = EXCLUDED.sist_endret,
    status = EXCLUDED.status,
    published = EXCLUDED.published,
    expires = EXCLUDED.expires,
    when_inactive = EXCLUDED.when_inactive,
    updated = EXCLUDED.updated,
    title = EXCLUDED.title,
    description = EXCLUDED.description,
    sourceurl = EXCLUDED.sourceurl,
    source = EXCLUDED.source,
    application_url = EXCLUDED.application_url,
    application_due = EXCLUDED.application_due,
    jobtitle = EXCLUDED.jobtitle,
    link = EXCLUDED.link,
    employer_homepage = EXCLUDED.employer_homepage,
    employer_orgnr = EXCLUDED.employer_orgnr,
    employer_description = EXCLUDED.employer_description,
    employer_name = EXCLUDED.employer_name,
    engagementtype = EXCLUDED.engagementtype,
    extent = EXCLUDED.extent,
    starttime = EXCLUDED.starttime,
    positioncount = EXCLUDED.positioncount,
    sector = EXCLUDED.sector;
