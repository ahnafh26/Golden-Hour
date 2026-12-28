const LINKS = [
  ["LinkedIn", "https://www.linkedin.com/in/ahnafhanif1/", <g key="i" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round"><rect x="3" y="3" width="18" height="18" rx="4.5" /><path d="M7.8 11v5.6M7.8 7.6v.01M11.6 16.6V11M11.6 13.6c0-3.4 4.8-3.6 4.8 0v3" /></g>],
  ["GitHub", "https://github.com/ahnafh26", <path key="i" fill="currentColor" d="M12 .297c-6.63 0-12 5.373-12 12 0 5.303 3.438 9.8 8.205 11.385.6.113.82-.258.82-.577 0-.285-.01-1.04-.015-2.04-3.338.724-4.042-1.61-4.042-1.61C4.422 18.07 3.633 17.7 3.633 17.7c-1.087-.744.084-.729.084-.729 1.205.084 1.838 1.236 1.838 1.236 1.07 1.835 2.809 1.305 3.495.998.108-.776.417-1.305.76-1.605-2.665-.3-5.466-1.332-5.466-5.93 0-1.31.465-2.38 1.235-3.22-.135-.303-.54-1.523.105-3.176 0 0 1.005-.322 3.3 1.23.96-.267 1.98-.399 3-.405 1.02.006 2.04.138 3 .405 2.28-1.552 3.285-1.23 3.285-1.23.645 1.653.24 2.873.12 3.176.765.84 1.23 1.91 1.23 3.22 0 4.61-2.805 5.625-5.475 5.92.42.36.81 1.096.81 2.22 0 1.606-.015 2.896-.015 3.286 0 .315.21.69.825.57C20.565 22.092 24 17.592 24 12.297c0-6.627-5.373-12-12-12" />],
  ["ahnafhanif.ca", "https://ahnafhanif.ca/", <g key="i" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round"><circle cx="12" cy="12" r="9" /><path d="M3 12h18M12 3c5 5.4 5 12.6 0 18M12 3c-5 5.4-5 12.6 0 18" /></g>],
];
export const REPO = "https://github.com/ahnafh26/Golden-Hour";

export default function Footer({ onPrivacy, privacyUrl }) {
  return (
    <footer className="foot">
      <div className="foot-in">
        <div><p className="foot-name">Built by Ahnaf Hanif</p><p className="body">Math at Waterloo, business at Laurier. Say hi if you catch a good one.</p></div>
        <ul>{LINKS.map(([name, href, icon]) => <li key={name}><a className="btn" href={href} target="_blank" rel="noopener"><svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">{icon}</svg>{name}</a></li>)}</ul>
        <p className="foot-more"><a href={REPO} target="_blank" rel="noopener">See the code</a><a href={privacyUrl} onClick={(e) => { if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return; e.preventDefault(); onPrivacy(); }}>Your privacy</a></p>
      </div>
    </footer>
  );
}
