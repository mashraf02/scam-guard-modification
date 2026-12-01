import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button";

export default function NotFound() {
  return (
    <div className="mx-auto flex min-h-[60vh] max-w-md flex-col items-center justify-center px-4 text-center">
      <p className="font-mono text-sm text-muted">404</p>
      <h1 className="mt-2 text-2xl font-semibold">This page doesn't exist</h1>
      <p className="mt-2 text-muted">The link may be broken, or the content was removed.</p>
      <div className="mt-6 flex gap-2"><Button asChild><Link to="/">Go home</Link></Button><Button asChild variant="secondary"><Link to="/search">Search</Link></Button></div>
    </div>
  );
}
