import Link from "next/link";

export default function NotFound() {
  return (
    <main className="page">
      <h1>Not in the study</h1>
      <p className="measure">
        That page is not in this build. <Link href="/">Back to the case</Link>.
      </p>
    </main>
  );
}
