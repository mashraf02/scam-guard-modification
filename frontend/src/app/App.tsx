import { Component, lazy, Suspense, useEffect } from "react";
import { Navigate, Outlet, Route, Routes, useLocation } from "react-router-dom";
import { SiteFooter } from "@/components/layout/SiteFooter";
import { SiteHeader } from "@/components/layout/SiteHeader";
import { Skeleton } from "@/components/ui/primitives";
import { isModerator, useAuth } from "@/store/auth";
import Home from "@/pages/Home";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const p = <T extends React.ComponentType<any>>(loader: () => Promise<{ default: T }>) => lazy(loader);
const Literacy = p(() => import("@/pages/Literacy"));
const Scams = p(() => import("@/pages/Scams"));
const ScamDetail = p(() => import("@/pages/ScamDetail"));
const Intelligence = p(() => import("@/pages/Intelligence"));
const IntelligenceDetail = p(() => import("@/pages/IntelligenceDetail"));
const Statistics = p(() => import("@/pages/Statistics"));
const Community = p(() => import("@/pages/Community"));
const PostDetail = p(() => import("@/pages/PostDetail"));
const ReportScam = p(() => import("@/pages/ReportScam"));
const Track = p(() => import("@/pages/Track"));
const NewsPage = p(() => import("@/pages/News"));
const Videos = p(() => import("@/pages/Videos"));
const Awareness = p(() => import("@/pages/Awareness"));
const AwarenessDetail = p(() => import("@/pages/AwarenessDetail"));
const Analyzer = p(() => import("@/pages/Analyzer"));
const CyberAid = p(() => import("@/pages/CyberAid"));
const Recovery = p(() => import("@/pages/Recovery"));
const RecoveryDetail = p(() => import("@/pages/RecoveryDetail"));
const SearchPage = p(() => import("@/pages/Search"));
const Profile = p(() => import("@/pages/Profile"));
const MyReport = p(() => import("@/pages/MyReport"));
const Notifications = p(() => import("@/pages/Notifications"));
const Auth = p(() => import("@/pages/Auth"));
const Legal = p(() => import("@/pages/Legal"));
const Takedown = p(() => import("@/pages/Takedown"));
const NotFound = p(() => import("@/pages/NotFound"));
const FeedPage = p(() => import("@/pages/feed/FeedPage"));
const AlertDetail = p(() => import("@/pages/feed/AlertDetail"));
const CheckUrl = p(() => import("@/pages/feed/CheckUrl"));
const SuspiciousWebsites = p(() => import("@/pages/feed/SuspiciousWebsites"));
const PhishingAlerts = p(() => import("@/pages/feed/PhishingAlerts"));
const About = p(() => import("@/pages/feed/About"));
const SubmitLink = p(() => import("@/pages/feed/SubmitLink"));
const SourcesPage = p(() => import("@/pages/feed/Sources"));
const ControlSubmissions = p(() => import("@/pages/control/Submissions"));
const ControlSources = p(() => import("@/pages/control/Sources"));
const ControlReview = p(() => import("@/pages/control/Review"));
const ControlLogs = p(() => import("@/pages/control/Logs"));
const ControlIntelligence = p(() => import("@/pages/control/IntelSettings"));
const ControlLayout = p(() => import("@/pages/control/ControlLayout"));
const ControlOverview = p(() => import("@/pages/control/Overview"));
const ControlModeration = p(() => import("@/pages/control/Moderation"));
const ControlTheme = p(() => import("@/pages/control/ThemeStudio"));
const ControlHomepage = p(() => import("@/pages/control/HomepageBuilder"));
const ControlAutomation = p(() => import("@/pages/control/Automation"));
const ControlAudit = p(() => import("@/pages/control/Audit"));

function PageFallback() {
  return (
    <div className="mx-auto max-w-7xl space-y-4 px-4 py-10 sm:px-6">
      <Skeleton className="h-8 w-64" /><Skeleton className="h-4 w-96" /><Skeleton className="mt-6 h-64 w-full" />
    </div>
  );
}

function ScrollTop() {
  const { pathname } = useLocation();
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);
  return null;
}

class ErrorBoundary extends Component<{ children: React.ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <div className="mx-auto max-w-md px-4 py-20 text-center">
        <h1 className="text-xl font-semibold">Something went wrong on this page</h1>
        <p className="mt-2 text-sm text-muted">Reload to try again. If it keeps happening, let us know.</p>
        <button onClick={() => location.reload()} className="mt-5 rounded-sg bg-primary px-4 py-2 text-sm font-medium text-on-primary">Reload</button>
      </div>
    );
  }
}

function PublicLayout() {
  return (
    <div className="flex min-h-dvh flex-col">
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-sg focus:bg-primary focus:px-3 focus:py-2 focus:text-on-primary">Skip to content</a>
      <SiteHeader />
      <main id="main" className="flex-1"><ErrorBoundary key={useLocation().pathname}><Suspense fallback={<PageFallback />}><Outlet /></Suspense></ErrorBoundary></main>
      <SiteFooter />
    </div>
  );
}

export function RequireAuth({ children, moderator }: { children: React.ReactNode; moderator?: boolean }) {  const { user, ready } = useAuth();
  const loc = useLocation();
  if (!ready) return <PageFallback />;
  if (!user) return <Navigate to={`/login?next=${encodeURIComponent(loc.pathname + loc.search)}`} replace />;
  if (moderator && !isModerator(user)) return <Navigate to="/" replace />;
  return <>{children}</>;
}

export default function App() {
  return (
    <>
      <ScrollTop />
      <Routes>
        <Route element={<PublicLayout />}>
          <Route index element={<Home />} />
          <Route path="literacy" element={<Literacy />} />
          <Route path="scams" element={<Scams />} />
          <Route path="scams/:slug" element={<ScamDetail />} />
          <Route path="intelligence" element={<Intelligence />} />
          <Route path="intelligence/:id" element={<IntelligenceDetail />} />
          <Route path="statistics" element={<Statistics />} />
          <Route path="community" element={<Community kind="post" />} />
          <Route path="community/:id" element={<PostDetail />} />
          <Route path="stories" element={<Community kind="story" />} />
          <Route path="report" element={<ReportScam />} />
          <Route path="track" element={<Track />} />
          <Route path="alerts" element={<FeedPage key="alerts" section="alerts" eyebrow="Latest scam alerts" seed={3}
            title={<>Every scam alert, <span className="ink-gradient">as it happens.</span></>}
            description="Collected automatically from Bangladeshi newspapers, TV, YouTube, official advisories and community sources. Each item links to the original." />} />
          <Route path="alerts/:id" element={<AlertDetail />} />
          <Route path="scam-news" element={<FeedPage key="news" section="news" eyebrow="Scam news" seed={8}
            title={<>Cybercrime and fraud <span className="ink-gradient">in the news.</span></>}
            description="Reports from Prothom Alo, The Daily Star, Dhaka Tribune, bdnews24, TBS, Somoy, Jamuna and more, filtered to scams and fraud." />} />
          <Route path="social-feed" element={<FeedPage key="social" section="social" eyebrow="Social media scam feed" seed={14}
            title={<>What people are <span className="ink-gradient">warning each other</span> about.</>}
            description="Public posts from community forums and authorised social sources. These are early warnings, labelled until reviewed." />} />
          <Route path="videos" element={<FeedPage key="videos" section="videos" layout="video" eyebrow="Scam videos" seed={21}
            title={<>Watch the reports, <span className="ink-gradient">right here.</span></>}
            description="Investigations and news reports from Bangladeshi TV and publishers on YouTube. Videos play on ScamGuard." />} />
          <Route path="financial-fraud" element={<FeedPage key="fin" section="financial" eyebrow="Financial fraud" seed={4}
            title={<>bKash, Nagad, Rocket <span className="ink-gradient">and bank fraud.</span></>}
            description="Mobile wallet tricks, OTP theft, fake loans, courier fees and shopping fraud." />} />
          <Route path="job-scams" element={<FeedPage key="jobs" section="jobs" eyebrow="Job scams" seed={6}
            title={<>Fake jobs, freelancing <span className="ink-gradient">and visa offers.</span></>}
            description="Fake recruitment circulars, pay-to-work task apps and overseas job and visa fraud." />} />
          <Route path="investment-scams" element={<FeedPage key="inv" section="investment" eyebrow="Investment scams" seed={12}
            title={<>Too-good returns, <span className="ink-gradient">vanishing apps.</span></>}
            description="Ponzi schemes, crypto and trading platforms, and online gambling traps." />} />
          <Route path="phishing-alerts" element={<PhishingAlerts />} />
          <Route path="suspicious-websites" element={<SuspiciousWebsites />} />
          <Route path="check-url" element={<CheckUrl />} />
          <Route path="about" element={<About />} />
          <Route path="submit-link" element={<SubmitLink />} />
          <Route path="sources" element={<SourcesPage />} />
          <Route path="news" element={<NewsPage />} />
          <Route path="news/archive" element={<NewsPage />} />
          <Route path="videos/archive" element={<Videos />} />
          <Route path="awareness" element={<Awareness />} />
          <Route path="awareness/:slug" element={<AwarenessDetail />} />
          <Route path="analyzer" element={<Analyzer />} />
          <Route path="cyberaid" element={<CyberAid />} />
          <Route path="recovery" element={<Recovery />} />
          <Route path="recovery/:slug" element={<RecoveryDetail />} />
          <Route path="search" element={<SearchPage />} />
          <Route path="me" element={<RequireAuth><Profile /></RequireAuth>} />
          <Route path="me/reports/:id" element={<RequireAuth><MyReport /></RequireAuth>} />
          <Route path="notifications" element={<RequireAuth><Notifications /></RequireAuth>} />
          <Route path="login" element={<Auth mode="login" />} />
          <Route path="register" element={<Auth mode="register" />} />
          <Route path="forgot-password" element={<Auth mode="forgot" />} />
          <Route path="reset-password" element={<Auth mode="reset" />} />
          <Route path="verify-email" element={<Auth mode="verify" />} />
          <Route path="legal/:page" element={<Legal />} />
          <Route path="takedown" element={<Takedown />} />
          <Route path="*" element={<NotFound />} />
        </Route>
        <Route path="control" element={<RequireAuth moderator><Suspense fallback={<PageFallback />}><ControlLayout /></Suspense></RequireAuth>}>
          <Route index element={<ControlOverview />} />
          <Route path="moderation" element={<ControlModeration />} />
          <Route path="theme" element={<ControlTheme />} />
          <Route path="homepage" element={<ControlHomepage />} />
          <Route path="automation" element={<ControlAutomation />} />
          <Route path="sources" element={<ControlSources />} />
          <Route path="review" element={<ControlReview />} />
          <Route path="submissions" element={<ControlSubmissions />} />
          <Route path="logs" element={<ControlLogs />} />
          <Route path="intelligence" element={<ControlIntelligence />} />
          <Route path="audit" element={<ControlAudit />} />
        </Route>
      </Routes>
    </>
  );
}
