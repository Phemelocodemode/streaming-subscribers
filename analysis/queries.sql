-- Who stays? Of 100 people who joined for something | Joined for | People | After 1 month | After 3 months | After 6 months | Rand paid in 6 months, each
select joined_for, max(people), format('{:.0f}', 100 * max(still_there) filter (month = 1)), format('{:.0f}', 100 * max(still_there) filter (month = 3)), format('{:.0f}', 100 * max(still_there) filter (month = 6)), format('R{:.0f}', 99 * sum(still_there) filter (month < 6)) from stay group by 1 order by max(still_there) filter (month = 6) desc;

-- Where do people stop watching? The five worst episodes | Series | Episode | Viewers who stop there | Share of people who got that far
select title, episode, stopped, format('{:.0f}%', 100 * stop_rate) from episodes order by stop_rate desc limit 5;

-- And a normal episode? | Series | Middle episode loses | Of 100 who start, finish
select title, format('{:.0f}%', 100 * median(stop_rate) filter (episode < 10)), format('{:.0f}', 100 * max(reached_share) filter (episode = 10)) from episodes group by 1 order by max(reached_share) filter (episode = 10) desc;

-- Did the new home page work? | Who was counted | Old page, people | New page, people | Cancelled, old | Cancelled, new | Change in points | Likely between | Is the 50/50 split fair?
select counted, format('{:,}', old_people), format('{:,}', new_people), format('{:.1f}%', 100 * old_rate), format('{:.1f}%', 100 * new_rate), format('{:.1f}', 100 * change), format('{:.1f} and {:.1f}', 100 * low, 100 * high), if(split_alarm > 10.8, 'No, people are missing', 'Yes') from readout order by counted;

-- For whom did it work? Everyone in the test | Who | Cancelled, old | Cancelled, new | Change in points | Likely between
with r as (select split, who, max(people) filter (version = 'old') as n0, max(people) filter (version = 'new') as n1, 1.0 * max(cancelled) filter (version = 'old') / n0 as a, 1.0 * max(cancelled) filter (version = 'new') / n1 as b, 1.96 * sqrt(a * (1 - a) / n0 + b * (1 - b) / n1) as half from test where counted = 'Everyone in the test' and split <> 'All' group by all)
select who, format('{:.1f}%', 100 * a), format('{:.1f}%', 100 * b), format('{:+.1f}', 100 * (b - a)), format('{:+.1f} and {:+.1f}', 100 * (b - a - half), 100 * (b - a + half)) from r order by split desc, b - a;
