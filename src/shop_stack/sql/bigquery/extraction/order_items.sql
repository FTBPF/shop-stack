SELECT
    oi.id,
    oi.order_id,
    oi.product_id,
    oi.status,
    oi.created_at,
    oi.sale_price
FROM `bigquery-public-data.thelook_ecommerce.order_items` AS oi
JOIN `bigquery-public-data.thelook_ecommerce.orders` AS o ON oi.order_id = o.order_id
WHERE o.created_at >= @start_date AND o.created_at < @end_date