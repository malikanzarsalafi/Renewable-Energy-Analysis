-- Q1 Renewable energy project distribution by country

SELECT
    country_name,
    COUNT(*) AS total_projects,
    SUM(CASE WHEN project_status = 'Operational'
        THEN 1 ELSE 0 END) AS operational_projects,
    SUM(CASE WHEN project_status = 'Planned'
        THEN 1 ELSE 0 END) AS planned_projects
FROM energy_projects
GROUP BY country_name
ORDER BY total_projects DESC;


-- Q2 Most common operational energy technologies

SELECT
    et.energy_type,
    COUNT(*) AS operational_projects,
    COUNT(DISTINCT ep.country_name) AS countries
FROM energy_projects ep
JOIN energy_types et
    ON ep.energy_type = et.energy_type
WHERE ep.project_status = 'Operational'
GROUP BY et.energy_type
ORDER BY operational_projects DESC;


-- Q3 Leading renewable electricity generation in 2024

SELECT
    country_name,
    energy_type,
    ROUND(
        SUM(electricity_generation_mwh) / 1000000,
        2
    ) AS generation_twh
FROM energy_generation
WHERE year = 2024
    AND electricity_generation_mwh IS NOT NULL
GROUP BY country_name, energy_type
ORDER BY generation_twh DESC
LIMIT 20;


-- Q4 Annual electricity price comparison

SELECT
    country_name,
    YEAR(date) AS year,
    currency,
    price_unit,
    ROUND(AVG(electricity_price), 2) AS average_price,
    COUNT(*) AS monthly_observations
FROM electricity_prices
WHERE YEAR(date) IN (2020, 2022, 2024)
    AND currency = 'EUR'
    AND electricity_price IS NOT NULL
GROUP BY
    country_name,
    YEAR(date),
    currency,
    price_unit
HAVING COUNT(*) = 12
    AND COUNT(DISTINCT MONTH(date)) = 12
ORDER BY country_name, year;


-- Q5 Electricity generation versus consumption in 2024

WITH generation AS (
    SELECT
        country_name,
        date,
        MAX(total_generation_mwh) AS generation_mwh
    FROM monthly_electricity_generation
    WHERE YEAR(date) = 2024
        AND total_generation_mwh IS NOT NULL
    GROUP BY country_name, date
    HAVING COUNT(*) = 1
),

consumption AS (
    SELECT
        country_name,
        date,
        MAX(electricity_consumption_mwh) AS consumption_mwh
    FROM electricity_consumption
    WHERE YEAR(date) = 2024
        AND electricity_consumption_mwh IS NOT NULL
    GROUP BY country_name, date
    HAVING COUNT(*) = 1
)

SELECT
    g.country_name,
    ROUND(SUM(g.generation_mwh) / 1000000, 2)
        AS generation_twh,
    ROUND(SUM(c.consumption_mwh) / 1000000, 2)
        AS consumption_twh,
    ROUND(
        SUM(g.generation_mwh - c.consumption_mwh)
        / 1000000,
        2
    ) AS difference_twh,
    COUNT(*) AS matched_months
FROM generation g
JOIN consumption c
    ON g.country_name = c.country_name
    AND g.date = c.date
GROUP BY g.country_name
HAVING COUNT(*) = 12
ORDER BY difference_twh DESC;


-- Q6 Renewable generation and electricity prices in 2024

WITH renewable AS (
    SELECT
        country_name,
        SUM(electricity_generation_mwh)
            AS renewable_generation_mwh
    FROM energy_generation
    WHERE year = 2024
        AND energy_type IN (
            'Wind', 'Solar', 'Hydro', 'Bioenergy'
        )
        AND electricity_generation_mwh IS NOT NULL
    GROUP BY country_name
    HAVING COUNT(DISTINCT energy_type) = 4
        AND COUNT(*) = 4
),

prices AS (
    SELECT
        country_name,
        price_unit,
        AVG(electricity_price) AS average_price
    FROM electricity_prices
    WHERE YEAR(date) = 2024
        AND currency = 'EUR'
        AND electricity_price IS NOT NULL
    GROUP BY country_name, price_unit
    HAVING COUNT(*) = 12
        AND COUNT(DISTINCT MONTH(date)) = 12
)

SELECT
    r.country_name,
    ROUND(
        r.renewable_generation_mwh / 1000000,
        2
    ) AS renewable_generation_twh,
    ROUND(p.average_price, 2) AS average_electricity_price,
    'EUR' AS currency,
    p.price_unit
FROM renewable r
JOIN prices p
    ON r.country_name = p.country_name
ORDER BY renewable_generation_twh DESC;


-- Q7 Media coverage by energy project data source

SELECT
    ds.source_name,
    COUNT(DISTINCT ep.project_id) AS total_projects,
    COUNT(DISTINCT m.project_id) AS projects_with_media,
    COUNT(m.media_id) AS media_references,
    COUNT(DISTINCT m.hdfs_path) AS unique_media_files,
    ROUND(
        100.0 * COUNT(DISTINCT m.project_id)
        / NULLIF(COUNT(DISTINCT ep.project_id), 0),
        2
    ) AS media_coverage_percentage
FROM energy_projects ep
JOIN data_sources ds
    ON ep.source_id = ds.source_id
LEFT JOIN media m
    ON ep.project_id = m.project_id
GROUP BY ds.source_name
ORDER BY media_references DESC;
