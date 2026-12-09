SELECT
    id,
    user_id,
    session_id,
    sequence_number,
    created_at,
    event_type
FROM `bigquery-public-data.thelook_ecommerce.events`
WHERE created_at >= @start_date AND created_at < @end_date