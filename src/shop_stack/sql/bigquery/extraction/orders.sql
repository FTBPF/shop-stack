SELECT
    order_id,
    user_id,
    status,
    created_at
FROM `bigquery-public-data.thelook_ecommerce.orders`
WHERE created_at >= @start_date AND created_at < @end_date