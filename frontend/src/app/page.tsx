import CTA from "@/components/landing/CTA";
import Footer from "@/components/landing/Footer";
import Header from "@/components/landing/Header";
import Hero from "@/components/landing/Hero";
import dynamic from "next/dynamic";

import { Metadata } from "next";

const TrustedBy = dynamic(() => import("@/components/landing/TrustedBy"));
const OperationalWorkflow = dynamic(() => import("@/components/landing/OperationalWorkflow"));
const StatsSection = dynamic(() => import("@/components/landing/StatsSection"));
const FeaturesGrid = dynamic(() => import("@/components/landing/FeaturesGrid"));
const AdvancedModules = dynamic(() => import("@/components/landing/AdvancedModules"));
const IntegrationEcosystem = dynamic(() => import("@/components/landing/IntegrationEcosystem"));
const Testimonial = dynamic(() => import("@/components/landing/Testimonial"));

export const metadata: Metadata = {
  title: "ThreatForge - Next-Gen AI Threat Detection",
  description: "Secure your infrastructure with ThreatForge's AI-powered threat detection. Real-time analysis of malware, steganography, and network anomalies.",
};

export default function LandingPage() {
  return (
    <div className="min-h-screen relative overflow-x-hidden selection:bg-primary selection:text-white">
      {/* ── Grid Background ─── */}
      <div
        className="fixed inset-0 pointer-events-none z-0 grid-fade-overlay"
        style={{
          backgroundImage: `
            linear-gradient(rgba(0,143,57,0.07) 1px, transparent 1px),
            linear-gradient(90deg, rgba(0,143,57,0.07) 1px, transparent 1px)
          `,
          backgroundSize: "40px 40px",
        }}
      />
      <div
        className="fixed inset-0 pointer-events-none z-0 grid-fade-overlay"
        style={{
          backgroundImage: `
            linear-gradient(rgba(0,143,57,0.025) 1px, transparent 1px),
            linear-gradient(90deg, rgba(0,143,57,0.025) 1px, transparent 1px)
          `,
          backgroundSize: "10px 10px",
        }}
      />

      {/* ── CRT Scanline ─── */}
      <div className="fixed inset-0 crt-overlay z-50 opacity-20 pointer-events-none" />

      {/* ── Main Content ─── */}
      <div className="max-w-7xl mx-auto px-5 md:px-10 flex flex-col min-h-screen relative z-10">
        <Header />
        <main className="flex-grow">
          <Hero />
          <TrustedBy />
          <OperationalWorkflow />
          <StatsSection />
          <FeaturesGrid />
          <AdvancedModules />
          <IntegrationEcosystem />
          <Testimonial />
          <CTA />
        </main>
        <Footer />
      </div>
    </div>
  );
}
