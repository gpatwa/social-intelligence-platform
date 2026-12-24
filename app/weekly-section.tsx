import { formatSnapshotDate } from "./data/evidence-snapshot";
import { topicName } from "./data/briefs";
import { formatWeeklyCell, formatWeeklyChange, weekly as snapshotWeekly } from "./data/weekly";

const weeklyPlatforms = [
  { key: "youtube", name: "YouTube", unit: "videos" },
  { key: "x", name: "X", unit: "posts" },
] as const;
const weeklyRange = (from: string, to: string) =>
  `${formatSnapshotDate(from)} to ${formatSnapshotDate(to)}`;

/** The rolling 7-day comparison: what has happened since the last full-week brief. */
export function WeeklySection() {
  const weekly = snapshotWeekly;
  return (
    <section className="ds-section" id="weekly" aria-labelledby="weekly-title">
      <h2 id="weekly-title">Last 7 days</h2>
      {weekly ? (
        <>
          <p className="ds-caption">
            Posts per topic in the last 7 days ({weeklyRange(weekly.currentFrom, weekly.currentTo)})
            against the 7 days before ({weeklyRange(weekly.previousFrom, weekly.previousTo)}).
          </p>
          {weeklyPlatforms.map((platform) => {
            const info = weekly.platforms[platform.key];
            return (
              <div key={platform.key}>
                <h3>{platform.name}</h3>
                {info.comparable ? (
                  <div className="ds-table-scroll">
                    <table className="ds-table ds-table-numeric">
                      <caption className="visually-hidden">
                        {`${platform.name} ${platform.unit} per topic, last 7 days against the previous 7 days, to ${formatSnapshotDate(weekly.currentTo)}`}
                      </caption>
                      <thead>
                        <tr>
                          <th scope="col">Topic</th>
                          <th scope="col">Last 7 days</th>
                          <th scope="col">Previous 7 days</th>
                          <th scope="col">Change</th>
                        </tr>
                      </thead>
                      <tbody>
                        {weekly.topics.map((topic) => {
                          const item = topic[platform.key];
                          return (
                            <tr key={topic.id}>
                              <th scope="row">{topicName(topic.id)}</th>
                              <td>{formatWeeklyCell(item.current, item.currentShare)}</td>
                              <td>{formatWeeklyCell(item.previous, item.previousShare)}</td>
                              <td>{formatWeeklyChange(item)}</td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <p className="ds-caption">Not enough data to compare: {info.reason}.</p>
                )}
              </div>
            );
          })}
          <p className="ds-source">
            Source: Databricks silver_social_posts, last 7 days{" "}
            {weeklyRange(weekly.currentFrom, weekly.currentTo)}, previous 7 days{" "}
            {weeklyRange(weekly.previousFrom, weekly.previousTo)}. Share of all posts we collected on
            that platform in the window.
          </p>
          <p className="ds-source">
            A week is compared only if it has posts on at least 5 of 7 days and at least 20 posts;
            collection gaps can change counts. Topic labels from keyword rules, about 55% accurate on
            a sealed test.
          </p>
        </>
      ) : (
        <p className="ds-caption">Week-over-week data is not available in this snapshot.</p>
      )}
    </section>
  );
}
