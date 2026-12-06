import { BrowserRouter, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { I18nProvider } from "./i18n/I18nContext";
import { SearchStateProvider } from "./lib/SearchContext";
import { AdminPage } from "./pages/AdminPage";
import { ConfirmPage } from "./pages/ConfirmPage";
import { DashboardPage } from "./pages/DashboardPage";
import { HoldStatusPage } from "./pages/HoldStatusPage";
import { HomePage } from "./pages/HomePage";
import { InsightsPage } from "./pages/InsightsPage";
import { JoinPharmacyPage } from "./pages/JoinPharmacyPage";
import { PharmacyDetailPage } from "./pages/PharmacyDetailPage";
import { PrivacyPage } from "./pages/PrivacyPage";
import { ResultsPage } from "./pages/ResultsPage";
import { SimulatorPage } from "./pages/SimulatorPage";

export function AppRoutes() {
  return (
    <Layout>
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/confirm" element={<ConfirmPage />} />
        <Route path="/results" element={<ResultsPage />} />
        <Route path="/pharmacy/:id" element={<PharmacyDetailPage />} />
        <Route path="/holds/:id" element={<HoldStatusPage />} />
        <Route path="/dashboard" element={<DashboardPage />} />
        <Route path="/sim" element={<SimulatorPage />} />
        <Route path="/join" element={<JoinPharmacyPage />} />
        <Route path="/admin" element={<AdminPage />} />
        <Route path="/admin/insights" element={<InsightsPage />} />
        <Route path="/privacy" element={<PrivacyPage />} />
      </Routes>
    </Layout>
  );
}

export default function App() {
  return (
    <I18nProvider>
      <SearchStateProvider>
        <BrowserRouter>
          <AppRoutes />
        </BrowserRouter>
      </SearchStateProvider>
    </I18nProvider>
  );
}
