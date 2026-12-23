-- The test, counted two ways. "Reported by the app" misses everybody whose app crashed. "Everyone in the test" doesn't.
with x as (select 'Everyone in the test' as counted, * from test_groups union all select 'Reported by the app', * from test_seen),
y as (select x.*, j.app, if(j.joined_for = 'Football', 'Football fans', 'Everyone else') as fans, (j.cancelled is not null and j.cancelled < date '2026-11-01') as left_us from x join joined_for j using (user_id)),
z as (select counted, version, 'All' as split, 'All' as who, left_us from y union all select counted, version, 'Fans', fans, left_us from y union all select counted, version, 'App', app, left_us from y)
select counted, split, who, version, count(*)::int as people, count(*) filter (left_us)::int as cancelled from z group by all
