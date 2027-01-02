"use client";

import { useEffect, useMemo, useState } from "react";

type PipelineStatus = {
  available: boolean;
  source: string;
  runId?: string;
  status: string;
  operationalStatus: string;
  completedAt?: string;
  activeRules?: number;
  videosDiscovered?: number;
  eventsEmitted?: number;
  searchCallsRemaining?: number;
  coreUnitsRemaining?: number;
  runAgeMinutes?: number;
  message?: string;
};

const initialStatus: PipelineStatus = {
  available: false,
  source: "Databricks · gold_connector_operations",
  status: "PENDING",
  operationalStatus: "LOADING",
  message: "Loading the latest collector report…",
};

export function PipelineStatusPanel() {
  const [snapshot, setSnapshot] = useState<PipelineStatus>(initialStatus);
  const [refreshing, setRefreshing] = useState(true);

  useEffect(() => {
    let active = true;
    const load = async () => {
      try {
        const response = await fetch("/api/pipeline-status", { cache: "no-store" });
        const value = (await response.json()) as PipelineStatus;
        if (active) setSnapshot(value);
      } catch {
        if (active) {
          setSnapshot({
            ...initialStatus,
            operationalStatus: "UNAVAILABLE",
            message: "The public status projection is temporarily unavailable.",
          });
        }
      } finally {
        if (active) setRefreshing(false);
      }
    };
    void load();
    const interval = window.setInterval(load, 60_000);
    return () => {
      active = false;
      window.clearInterval(interval);
    };
  }, []);

  const tone = useMemo(() => {
    if (snapshot.operationalStatus === "HEALTHY") return "ok";
    if (snapshot.operationalStatus === "STALE" || snapshot.operationalStatus === "QUOTA_GUARD") return "warn";
    if (snapshot.operationalStatus === "DEGRADED") return "bad";
    return "none";
  }, [snapshot.operationalStatus]);

  const completedLabel = snapshot.completedAt
    ? new Intl.DateTimeFormat("en-US", {
        month: "short",
        day: "numeric",
        year: "numeric",
        hour: "numeric",
        minute: "2-digit",
        timeZoneName: "short",
      }).format(new Date(snapshot.completedAt))
    : "Waiting for first heartbeat";

  const statusWords = snapshot.operationalStatus.replaceAll("_", " ").toLowerCase();
  const statusLabel = statusWords.charAt(0).toUpperCase() + statusWords.slice(1);

  // A failed run must never be presented as the last successful one.
  const lastRun = !snapshot.available
    ? "Last successful run: none reported"
    : snapshot.status === "SUCCESS"
      ? `Last successful run: ${completedLabel}`
      : `Latest run did not succeed: ${completedLabel}`;

  return (
    <section className="ds-section ds-section-split" id="status" aria-labelledby="status-title">
      <h2 id="status-title">Pipeline status</h2>

      <div className="ds-status-strip">
        <span className="ds-status-state" role="status">
          <i className={`ds-dot ds-dot-${tone}`} aria-hidden="true" />
          {refreshing ? "Refreshing" : statusLabel}
        </span>
        <span>{lastRun}</span>
        <span>YouTube · {refreshing ? "loading" : formatAge(snapshot.runAgeMinutes)}</span>
      </div>

      <p className="ds-source">
        Only the YouTube collector reports here today. X and GitHub runs are not part of this panel.
      </p>

      <details className="ds-details">
        <summary>Run details</summary>
        <p>
          {snapshot.available
            ? `Latest run received. Completed ${completedLabel}. The public projection refreshes every minute.`
            : snapshot.message}
        </p>

        <dl className="ds-stats">
          <div>
            <dt>Events emitted</dt>
            <dd>{formatMetric(snapshot.eventsEmitted)}</dd>
            <dd className="ds-stat-note">latest collection run</dd>
          </div>
          <div>
            <dt>Videos discovered</dt>
            <dd>{formatMetric(snapshot.videosDiscovered)}</dd>
            <dd className="ds-stat-note">public source objects</dd>
          </div>
          <div>
            <dt>Search headroom</dt>
            <dd>{formatMetric(snapshot.searchCallsRemaining)}</dd>
            <dd className="ds-stat-note">calls remaining today</dd>
          </div>
          <div>
            <dt>Core headroom</dt>
            <dd>{formatMetric(snapshot.coreUnitsRemaining)}</dd>
            <dd className="ds-stat-note">quota units remaining</dd>
          </div>
        </dl>

        <ol className="ds-stages" aria-label="Pipeline stage health">
          <StatusStage label="Collect" detail="YouTube API" state={snapshot.status} />
          <StatusStage label="Land" detail="Databricks volume" state={snapshot.available ? "SUCCESS" : "PENDING"} />
          <StatusStage label="Measure" detail="Gold operations" state={snapshot.operationalStatus} />
          <StatusStage label="Publish" detail="Safe status view" state={snapshot.available ? "SUCCESS" : "PENDING"} />
        </ol>

        <p className="ds-source">Source: {snapshot.source}.</p>
      </details>
    </section>
  );
}

function StatusStage({ label, detail, state }: { label: string; detail: string; state: string }) {
  const isGood = state === "SUCCESS" || state === "HEALTHY";
  return (
    <li>
      <i className={isGood ? "ds-dot ds-dot-ok" : "ds-dot ds-dot-none"} aria-hidden="true" />
      <b>{label}</b>
      <span>{detail}</span>
      <span>{isGood ? "OK" : "Not confirmed"}</span>
    </li>
  );
}

function formatAge(minutes?: number) {
  if (typeof minutes !== "number") return "no report";
  if (minutes < 60) return `${minutes} min ago`;
  if (minutes < 48 * 60) return `${Math.floor(minutes / 60)} h ago`;
  return `${Math.floor(minutes / 1440)} days ago`;
}

function formatMetric(value?: number) {
  return typeof value === "number" ? value.toLocaleString("en-US") : "—";
}
