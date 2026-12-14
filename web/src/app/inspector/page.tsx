import Inspector from "./inspector";

export const metadata = {
  title: "Diary inspector · Foshol Khata",
  robots: { index: false, follow: false },
};

export default function Page() {
  return <Inspector />;
}
