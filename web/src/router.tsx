import type { RouteObject } from "react-router-dom";
import RequireAuth from "./auth/RequireAuth";
import Home from "./pages/Home";
import Login from "./pages/Login";
import Onboarding from "./pages/Onboarding";
import Register from "./pages/Register";
import ReviewPlaceholder from "./pages/ReviewPlaceholder";

export const routes: RouteObject[] = [
  { path: "/login", element: <Login /> },
  { path: "/register", element: <Register /> },
  { path: "/", element: <RequireAuth><Home /></RequireAuth> },
  { path: "/onboarding", element: <RequireAuth><Onboarding /></RequireAuth> },
  { path: "/review", element: <RequireAuth><ReviewPlaceholder /></RequireAuth> },
];
