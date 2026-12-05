import type { RouteObject } from "react-router-dom";
import Login from "./pages/Login";
import Register from "./pages/Register";
import ReviewPlaceholder from "./pages/ReviewPlaceholder";

// Home / Onboarding are placeholders until Tasks 6 / 5 replace them.
export const routes: RouteObject[] = [
  { path: "/login", element: <Login /> },
  { path: "/register", element: <Register /> },
  { path: "/", element: <div>Home</div> },
  { path: "/onboarding", element: <div>Onboarding</div> },
  { path: "/review", element: <ReviewPlaceholder /> },
];
