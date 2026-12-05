import type { RouteObject } from "react-router-dom";
import RequireAuth from "./auth/RequireAuth";
import Login from "./pages/Login";
import Onboarding from "./pages/Onboarding";
import Register from "./pages/Register";
import ReviewPlaceholder from "./pages/ReviewPlaceholder";

// Home is a placeholder until Task 6 replaces it.
export const routes: RouteObject[] = [
  { path: "/login", element: <Login /> },
  { path: "/register", element: <Register /> },
  { path: "/", element: <RequireAuth><div>Home</div></RequireAuth> },
  { path: "/onboarding", element: <RequireAuth><Onboarding /></RequireAuth> },
  { path: "/review", element: <RequireAuth><ReviewPlaceholder /></RequireAuth> },
];
