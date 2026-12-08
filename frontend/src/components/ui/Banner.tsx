type BannerStatus = "info" | "success" | "warning" | "error";

const icons: Record<BannerStatus, string> = {
  info: "M12 11v6m0-10h.01",
  success: "m7 12 3 3 7-7",
  warning: "M12 7v6m0 4h.01",
  error: "m8 8 8 8m0-8-8 8",
};

export default function Banner({ status = "info", children, action }: {
  status?: BannerStatus;
  children: React.ReactNode;
  action?: React.ReactNode;
}) {
  return (
    <div className="campus-banner" data-status={status} role={status === "error" ? "alert" : "status"}>
      <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
        {status === "warning"
          ? <path d="m10.7 3.8-8 14A1.5 1.5 0 0 0 4 20h16a1.5 1.5 0 0 0 1.3-2.2l-8-14a1.5 1.5 0 0 0-2.6 0Z" />
          : <circle cx="12" cy="12" r="9" />}
        <path d={icons[status]} />
      </svg>
      <div className="campus-banner-copy">{children}</div>
      {action && <div className="campus-banner-action">{action}</div>}
    </div>
  );
}
