import React, { useCallback, useEffect, useState } from "react";
import { FileBarChart2, Cloud, Download } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { api } from "../../services/api";
import { extractErrorMessage, formatTimestamp } from "../../utils/formatters";

export function ReportsAuditPage() {
  const { selectedSiteId } = useAuth();
  const [report, setReport] = useState(null);
  const [audits, setAudits] = useState([]);
  const [awsEvidence, setAwsEvidence] = useState(null);
  const [exportStatus, setExportStatus] = useState("");
  const [error, setError] = useState("");

  const loadData = useCallback(async () => {
    if (!selectedSiteId) return;
    setError("");
    try {
      const [rep, aud] = await Promise.all([api.getReportSummary(selectedSiteId), api.listAuditLogs()]);
      setReport(rep);
      setAudits(aud);
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  }, [selectedSiteId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleExport = async () => {
    setError("");
    try {
      const res = await api.exportReport(selectedSiteId, "json", true);
      setExportStatus(`Exported report & recorded AWS S3 archive status: ${res.aws_archive?.status}`);
      const blob = new Blob([JSON.stringify(res.report, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `wintershift-site-${selectedSiteId}-report.json`;
      a.click();
      URL.revokeObjectURL(url);
      loadData();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleAwsTest = async () => {
    setError("");
    try {
      const res = await api.runAwsSelfTest();
      setAwsEvidence(res);
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-xl font-bold text-white flex items-center gap-2">
          <FileBarChart2 className="h-5 w-5 text-sky-400" /> Operational Reports, Audit Trail &amp; AWS Evidence
        </h1>
        <div className="flex gap-2">
          <button type="button" onClick={handleExport} className="inline-flex items-center gap-1.5 rounded-xl bg-sky-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-sky-400">
            <Download className="h-4 w-4" /> Export Report + S3 Archive
          </button>
          <button type="button" onClick={handleAwsTest} className="inline-flex items-center gap-1.5 rounded-xl border border-amber-500/50 bg-amber-500/10 px-4 py-2 text-xs font-semibold text-amber-200 hover:bg-amber-500/20">
            <Cloud className="h-4 w-4" /> Verify AWS S3/SNS/CW Integration
          </button>
        </div>
      </div>

      {error && <div className="rounded-xl border border-red-500/40 bg-red-500/15 p-3 text-xs text-red-200">{error}</div>}
      {exportStatus && <div className="rounded-xl border border-sky-500/40 bg-sky-500/15 p-3 text-xs text-sky-200">{exportStatus}</div>}

      {awsEvidence && (
        <div className="frost-card rounded-2xl p-5 space-y-2">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold text-amber-300">Verified AWS Boto3 Integration Output</h2>
            <span className="rounded bg-emerald-500/20 px-2 py-0.5 text-[11px] font-semibold text-emerald-300">
              Cost: ${awsEvidence.billing_impact_usd ?? 0} USD
            </span>
          </div>
          <pre className="overflow-x-auto rounded-xl bg-arctic-950 p-3 font-mono text-[11px] text-sky-200">
            {JSON.stringify(awsEvidence, null, 2)}
          </pre>
        </div>
      )}

      {report && (
        <div className="frost-card rounded-2xl p-5 space-y-2">
          <h2 className="text-sm font-bold text-white">Live Operational Report Snapshot</h2>
          <pre className="overflow-x-auto rounded-xl bg-arctic-950 p-3 font-mono text-[11px] text-slate-200">
            {JSON.stringify(report, null, 2)}
          </pre>
        </div>
      )}

      <div className="frost-card rounded-2xl p-5 overflow-x-auto">
        <h2 className="mb-3 text-sm font-bold text-white">Immutable Audit Log</h2>
        <table className="w-full text-left text-xs">
          <thead className="border-b border-slate-800 text-slate-400">
            <tr>
              <th className="py-2 pr-3">Timestamp</th>
              <th className="py-2 pr-3">Action</th>
              <th className="py-2 pr-3">Resource</th>
              <th className="py-2">Details</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/60">
            {audits.slice(0, 25).map((a) => (
              <tr key={a.id}>
                <td className="py-2 pr-3 text-slate-400">{formatTimestamp(a.created_at)}</td>
                <td className="py-2 pr-3 font-mono text-sky-300">{a.action}</td>
                <td className="py-2 pr-3">{a.resource_type} #{a.resource_id}</td>
                <td className="py-2 font-mono text-[11px] text-slate-300">{JSON.stringify(a.details_json)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
