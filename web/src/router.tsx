import type { RouteObject } from "react-router-dom";
import RequireAuth from "./auth/RequireAuth";
import BookPage from "./pages/BookPage";
import GoalCreate from "./pages/GoalCreate";
import Home from "./pages/Home";
import Login from "./pages/Login";
import Onboarding from "./pages/Onboarding";
import Profile from "./pages/Profile";
import Register from "./pages/Register";
import Review from "./pages/Review";
import Suspended from "./pages/Suspended";

export const routes: RouteObject[] = [
  { path: "/login", element: <Login /> },
  { path: "/register", element: <Register /> },
  { path: "/", element: <RequireAuth><Home /></RequireAuth> },
  { path: "/onboarding", element: <RequireAuth><Onboarding /></RequireAuth> },
  { path: "/review", element: <RequireAuth><Review /></RequireAuth> },
  { path: "/goal", element: <RequireAuth><GoalCreate /></RequireAuth> },
  { path: "/profile", element: <RequireAuth><Profile /></RequireAuth> },
  { path: "/book/:slug", element: <RequireAuth><BookPage /></RequireAuth> },
  { path: "/suspended", element: <RequireAuth><Suspended /></RequireAuth> },
];
