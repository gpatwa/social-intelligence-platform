import Link from "next/link";

export function BrandLink() {
  return (
    <Link className="brand" href="/" aria-label="Social Intelligence home">
      <span className="brand-mark" aria-hidden="true">
        <i />
        <i />
        <i />
      </span>
      <b>Social Intelligence</b>
    </Link>
  );
}
