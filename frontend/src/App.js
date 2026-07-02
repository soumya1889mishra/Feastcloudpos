import "@/App.css";
import "@/index.css";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { Toaster } from "sonner";
import { I18nProvider } from "@/lib/i18n";
import { getUser } from "@/lib/api";

import Login from "@/pages/Login";
import TaskFeed from "@/pages/TaskFeed";
import POS from "@/pages/POS";
import KDS from "@/pages/KDS";
import Inventory from "@/pages/Inventory";
import Recipes from "@/pages/Recipes";
import Attendance from "@/pages/Attendance";
import Dashboard from "@/pages/Dashboard";
import Procurement from "@/pages/Procurement";
import CRM from "@/pages/CRM";
import Payroll from "@/pages/Payroll";
import Onboarding from "@/pages/Onboarding";
import Settings from "@/pages/Settings";
import VendorAccept from "@/pages/VendorAccept";
import Production from "@/pages/Production";
import Organization from "@/pages/Organization";
import Signup from "@/pages/Signup";
import MenuAdmin from "@/pages/MenuAdmin";
import Tables from "@/pages/Tables";
import Layout from "@/components/Layout";

function Private({ children, dark }) {
  const user = getUser();
  if (!user) return <Navigate to="/login" replace />;
  return <Layout dark={dark}>{children}</Layout>;
}

function Root() {
  const user = getUser();
  if (!user) return <Navigate to="/login" replace />;
  const target =
    user.role === "chef" ? "/kds" :
    user.role === "cashier" ? "/pos" :
    (user.role === "owner" || user.role === "manager") ? "/dashboard" : "/tasks";
  return <Navigate to={target} replace />;
}

export default function App() {
  return (
    <I18nProvider>
      <BrowserRouter>
        <Toaster position="top-right" richColors />
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/signup" element={<Signup />} />
          <Route path="/" element={<Root />} />
          <Route path="/tasks" element={<Private><TaskFeed /></Private>} />
          <Route path="/pos" element={<Private><POS /></Private>} />
          <Route path="/kds" element={<Private><KDS /></Private>} />
          <Route path="/inventory" element={<Private><Inventory /></Private>} />
          <Route path="/recipes" element={<Private><Recipes /></Private>} />
          <Route path="/attendance" element={<Private><Attendance /></Private>} />
          <Route path="/dashboard" element={<Private><Dashboard /></Private>} />
          <Route path="/procurement" element={<Private><Procurement /></Private>} />
          <Route path="/crm" element={<Private><CRM /></Private>} />
          <Route path="/payroll" element={<Private><Payroll /></Private>} />
          <Route path="/onboarding" element={<Private><Onboarding /></Private>} />
          <Route path="/settings" element={<Private><Settings /></Private>} />
          <Route path="/production" element={<Private><Production /></Private>} />
          <Route path="/organization" element={<Private><Organization /></Private>} />
          <Route path="/menu-admin" element={<Private><MenuAdmin /></Private>} />
          <Route path="/tables" element={<Private><Tables /></Private>} />
          <Route path="/vendor/accept/:poId" element={<VendorAccept />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </I18nProvider>
  );
}
