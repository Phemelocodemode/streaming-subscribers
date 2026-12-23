-- How many of the people who start a series reach each episode, and how many of those stop there.
with r as (select title, user_id, max(episode) as last from plays join titles t using (title) where t.episodes = 10 group by all having min(started_at) < timestamp '2026-10-15' and min(episode) = 1),
e as (select unnest(generate_series(1, 10)) as episode)
select r.title, t.kind, e.episode::int as episode, count(*)::int as started, count(*) filter (last >= episode)::int as reached, count(*) filter (last = episode and episode < 10)::int as stopped,
    count(*) filter (last >= episode)::double / count(*) as reached_share, count(*) filter (last = episode and episode < 10)::double / nullif(count(*) filter (last >= episode), 0) as stop_rate
from r join titles t using (title) cross join e group by all
