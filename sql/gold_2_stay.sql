-- Of 100 people who joined, how many are still there after each month? Only people who joined long enough ago to know.
with m as (select unnest(generate_series(0, 6)) as month)
select j.joined_for, m.month::int as month, count(*)::int as people, count(*) filter (cancelled is null or cancelled > joined + (30 * month)::int)::double / count(*) as still_there
from joined_for j cross join m where j.joined <= date '2026-11-30' - 181 and joined_for <> 'Never watched' group by all
