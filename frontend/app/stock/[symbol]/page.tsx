import StockView from "./StockView";

// In preview (static export) mode every demo symbol is pre-rendered; otherwise pages render on demand.
export function generateStaticParams() {
  if (process.env.NEXT_PUBLIC_PREVIEW !== "1") return [];
  return ["DEMOCONS","DEMORETAIL","DEMODEF","DEMOEMS","DEMOPOWER","DEMOCHEM","DEMOPHARMA","DEMODIAG","DEMOAUTO","DEMOSMALL","DEMOIT","DEMOBANK"].map((symbol) => ({ symbol }));
}

export default async function StockPage({ params }: { params: Promise<{ symbol: string }> }) {
  const { symbol } = await params;
  return <StockView symbol={symbol} />;
}
