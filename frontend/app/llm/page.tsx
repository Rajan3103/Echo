"use client";

import { useState, useEffect } from "react";
import Link from "next/link";

export default function LLMDashboard() {
  const [hardware, setHardware] = useState<any>(null);
  const [models, setModels] = useState<any[]>([]);
  const [isPulling, setIsPulling] = useState<string | null>(null);
  const [benchmarkResult, setBenchmarkResult] = useState<any>(null);
  const [isBenchmarking, setIsBenchmarking] = useState(false);

  useEffect(() => {
    fetchHardware();
    fetchModels();
  }, []);

  const fetchHardware = async () => {
    try {
      const res = await fetch("http://localhost:8000/api/llm/hardware");
      const data = await res.json();
      setHardware(data);
    } catch (e) {
      console.error("Failed to fetch hardware");
    }
  };

  const fetchModels = async () => {
    try {
      const res = await fetch("http://localhost:8000/api/llm/models");
      const data = await res.json();
      setModels(data.models || []);
    } catch (e) {
      console.error("Failed to fetch models");
    }
  };

  const handlePull = async (modelName: string) => {
    setIsPulling(modelName);
    try {
      await fetch("http://localhost:8000/api/llm/pull", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ model_name: modelName }),
      });
      // In a real app, this takes a long time. For MVP, we alert when done.
      alert(`Successfully triggered pull for ${modelName}.`);
      fetchModels();
    } catch (e) {
      alert("Failed to pull model.");
    } finally {
      setIsPulling(null);
    }
  };

  const handleDelete = async (modelName: string) => {
    if (!confirm(`Are you sure you want to delete ${modelName}?`)) return;
    try {
      await fetch(`http://localhost:8000/api/llm/models/${modelName}`, {
        method: "DELETE",
      });
      fetchModels();
    } catch (e) {
      alert("Failed to delete model.");
    }
  };

  const handleBenchmark = async (modelName: string) => {
    setIsBenchmarking(true);
    setBenchmarkResult(null);
    try {
      const res = await fetch("http://localhost:8000/api/llm/benchmark", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ model_name: modelName }),
      });
      
      if (!res.ok) throw new Error("Benchmark failed");
      
      const data = await res.json();
      setBenchmarkResult(data);
    } catch (e) {
      alert("Failed to benchmark model. Make sure Ollama is running.");
    } finally {
      setIsBenchmarking(false);
    }
  };

  const modelHub = [
    { name: "llama3", description: "Meta's highly capable 8B model.", size: "4.7 GB" },
    { name: "mistral", description: "The 7B model that hits above its weight.", size: "4.1 GB" },
    { name: "qwen2.5:7b", description: "Alibaba's advanced multilingual model.", size: "4.5 GB" },
    { name: "deepseek-coder", description: "Specialized model for coding tasks.", size: "3.8 GB" },
  ];

  return (
    <div className="flex h-screen bg-gray-50 font-sans text-gray-900">
      {/* Sidebar Navigation */}
      <div className="w-64 bg-white border-r border-gray-200 flex flex-col">
        <div className="p-4 border-b border-gray-200 flex items-center space-x-3">
          <div className="bg-indigo-600 text-white p-2 rounded-lg">
            <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 002-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10"></path></svg>
          </div>
          <h1 className="text-xl font-black tracking-tight">ECHO</h1>
        </div>
        
        <nav className="flex-1 p-4 space-y-1">
          <div className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-2 mt-4">Core</div>
          <Link href="/" className="flex items-center px-3 py-2 text-gray-600 hover:bg-gray-50 rounded-md font-medium">
            <span className="mr-3 text-gray-400">⚡</span> Orchestrator
          </Link>
          <Link href="/llm" className="flex items-center px-3 py-2 bg-indigo-50 text-indigo-700 rounded-md font-medium">
            <span className="mr-3">🧠</span> Local LLMs
          </Link>
        </nav>
      </div>

      {/* Main Content */}
      <div className="flex-1 overflow-y-auto">
        <header className="bg-white h-16 border-b border-gray-200 flex items-center px-8 shadow-sm">
          <h2 className="text-lg font-semibold">Local LLM Manager</h2>
        </header>

        <div className="p-8 max-w-6xl mx-auto space-y-8">
          
          {/* Top Row: Hardware & Benchmarks */}
          <div className="grid grid-cols-2 gap-8">
            
            {/* Hardware Profile */}
            <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
              <h3 className="text-lg font-bold mb-4 flex items-center">
                <span className="mr-2">🖥️</span> System Hardware
              </h3>
              {hardware ? (
                <div className="space-y-4">
                  <div className="flex justify-between items-center pb-3 border-b border-gray-100">
                    <span className="text-gray-500">GPU</span>
                    <span className={`font-medium ${hardware.has_gpu ? 'text-green-600' : 'text-gray-900'}`}>
                      {hardware.gpu_name}
                    </span>
                  </div>
                  <div className="flex justify-between items-center pb-3 border-b border-gray-100">
                    <span className="text-gray-500">VRAM (Video Memory)</span>
                    <span className="font-medium">{hardware.vram_total_mb} MB</span>
                  </div>
                  <div className="flex justify-between items-center pb-3 border-b border-gray-100">
                    <span className="text-gray-500">RAM (System Memory)</span>
                    <span className="font-medium">{hardware.ram_total_mb} MB</span>
                  </div>
                  <div className="pt-2 bg-blue-50 p-4 rounded-lg mt-4">
                    <p className="text-sm text-blue-800 font-medium mb-1">AI Recommendation</p>
                    <p className="text-xs text-blue-600">Based on your hardware, we recommend downloading models with <strong className="font-bold">{hardware.recommended_quantization}</strong> quantization for optimal speed and intelligence.</p>
                  </div>
                </div>
              ) : (
                <div className="animate-pulse flex space-x-4">
                  <div className="flex-1 space-y-4 py-1">
                    <div className="h-4 bg-gray-200 rounded w-3/4"></div>
                    <div className="h-4 bg-gray-200 rounded w-1/2"></div>
                  </div>
                </div>
              )}
            </div>

            {/* Performance Benchmark */}
            <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
              <h3 className="text-lg font-bold mb-4 flex items-center">
                <span className="mr-2">🚀</span> Performance Benchmarks
              </h3>
              {isBenchmarking ? (
                <div className="h-48 flex flex-col items-center justify-center text-indigo-600 space-y-3">
                  <svg className="animate-spin h-8 w-8" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                  </svg>
                  <span className="text-sm font-medium">Running inference test...</span>
                </div>
              ) : benchmarkResult ? (
                <div className="space-y-4">
                  <div className="text-center p-4 bg-gray-50 rounded-lg border border-gray-100">
                    <p className="text-sm text-gray-500 uppercase tracking-wide font-semibold mb-1">Tokens Per Second</p>
                    <p className="text-4xl font-black text-indigo-600">{benchmarkResult.tokens_per_second.toFixed(1)} <span className="text-base text-gray-500 font-normal">t/s</span></p>
                  </div>
                  <div className="flex justify-between items-center text-sm px-2">
                    <span className="text-gray-500">Model Tested</span>
                    <span className="font-semibold text-gray-900">{benchmarkResult.model}</span>
                  </div>
                  <div className="flex justify-between items-center text-sm px-2">
                    <span className="text-gray-500">Time To First Token</span>
                    <span className="font-semibold text-gray-900">{benchmarkResult.time_to_first_token_ms.toFixed(0)} ms</span>
                  </div>
                </div>
              ) : (
                <div className="h-48 flex items-center justify-center text-gray-400 text-sm text-center px-8 border-2 border-dashed border-gray-200 rounded-lg">
                  Run a benchmark from your installed models below to test your hardware performance.
                </div>
              )}
            </div>

          </div>

          {/* Bottom Row: Model Management */}
          <div className="bg-white rounded-xl shadow-sm border border-gray-200 overflow-hidden">
            <div className="px-6 py-4 border-b border-gray-200 bg-gray-50 flex justify-between items-center">
              <h3 className="text-lg font-bold">Installed Models</h3>
              <button onClick={fetchModels} className="text-sm text-indigo-600 hover:text-indigo-800 font-medium">
                Refresh List
              </button>
            </div>
            <div className="p-0">
              {models.length === 0 ? (
                <div className="p-8 text-center text-gray-500">
                  No models installed locally. Download one from the Hub below.
                </div>
              ) : (
                <ul className="divide-y divide-gray-200">
                  {models.map((m) => (
                    <li key={m.name} className="p-6 hover:bg-gray-50 flex justify-between items-center transition-colors">
                      <div>
                        <h4 className="text-lg font-bold text-gray-900">{m.name}</h4>
                        <p className="text-sm text-gray-500 mt-1">Size: {m.size_gb} GB</p>
                      </div>
                      <div className="flex space-x-3">
                        <button 
                          onClick={() => handleBenchmark(m.name)}
                          className="px-4 py-2 text-sm font-medium text-indigo-700 bg-indigo-100 hover:bg-indigo-200 rounded-md transition-colors"
                        >
                          Benchmark
                        </button>
                        <button 
                          onClick={() => handleDelete(m.name)}
                          className="px-4 py-2 text-sm font-medium text-red-700 bg-red-50 hover:bg-red-100 rounded-md transition-colors"
                        >
                          Delete
                        </button>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>

          {/* Model Hub */}
          <div>
            <h3 className="text-xl font-bold mb-4">Model Hub</h3>
            <div className="grid grid-cols-4 gap-4">
              {modelHub.map((hubModel) => (
                <div key={hubModel.name} className="bg-white p-5 rounded-xl border border-gray-200 shadow-sm hover:shadow-md transition-shadow">
                  <h4 className="font-bold text-gray-900 text-lg mb-1">{hubModel.name}</h4>
                  <p className="text-xs text-gray-500 mb-4 h-8">{hubModel.description}</p>
                  
                  <div className="flex items-center justify-between mt-auto">
                    <span className="text-xs font-semibold text-gray-400">{hubModel.size}</span>
                    <button
                      onClick={() => handlePull(hubModel.name)}
                      disabled={isPulling === hubModel.name || models.some(m => m.name === hubModel.name)}
                      className={`px-3 py-1.5 text-xs font-bold rounded shadow-sm ${
                        models.some(m => m.name === hubModel.name) 
                          ? 'bg-green-100 text-green-700 cursor-not-allowed'
                          : isPulling === hubModel.name
                            ? 'bg-indigo-300 text-white cursor-wait'
                            : 'bg-gray-900 text-white hover:bg-gray-800'
                      }`}
                    >
                      {models.some(m => m.name === hubModel.name) ? 'Installed' : isPulling === hubModel.name ? 'Downloading...' : 'Download'}
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>

        </div>
      </div>
    </div>
  );
}
