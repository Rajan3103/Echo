"use client";

import { useState, useEffect } from "react";

export default function PluginDashboard() {
  const [activeTab, setActiveTab] = useState<"marketplace" | "installed">("marketplace");
  const [marketplace, setMarketplace] = useState<any[]>([]);
  const [installed, setInstalled] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  // Install modal state
  const [selectedPlugin, setSelectedPlugin] = useState<any>(null);
  const [installing, setInstalling] = useState(false);

  const loadData = async () => {
    setLoading(true);
    try {
      const resMarket = await fetch("http://localhost:8000/api/plugins/marketplace");
      const marketData = await resMarket.json();
      setMarketplace(marketData);

      const resInst = await fetch("http://localhost:8000/api/plugins/installed");
      const instData = await resInst.json();
      setInstalled(instData);
    } catch (e) {
      console.error("Failed to load plugin data", e);
    }
    setLoading(false);
  };

  useEffect(() => {
    loadData();
  }, [activeTab]);

  const handleInstall = async () => {
    if (!selectedPlugin) return;
    setInstalling(true);
    try {
      await fetch("http://localhost:8000/api/plugins/install", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          plugin_id: selectedPlugin.id,
          granted_permissions: selectedPlugin.permissions, // Granting all requested for demo
        }),
      });
      setSelectedPlugin(null);
      await loadData();
      setActiveTab("installed");
    } catch (e) {
      console.error(e);
    }
    setInstalling(false);
  };

  const handleToggle = async (plugin_id: string) => {
    try {
      await fetch(`http://localhost:8000/api/plugins/toggle/${plugin_id}`, {
        method: "POST",
      });
      await loadData();
    } catch (e) {
      console.error(e);
    }
  };

  return (
    <div className="min-h-screen bg-gray-50 font-sans text-gray-900">
      {/* Header */}
      <header className="bg-white border-b border-gray-200 sticky top-0 z-10">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex justify-between items-center h-16">
            <div className="flex items-center space-x-3">
              <div className="bg-gradient-to-br from-indigo-500 to-purple-600 text-white p-2 rounded-lg shadow-sm">
                <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 002-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10"></path></svg>
              </div>
              <h1 className="text-xl font-bold tracking-tight text-gray-900">Echo Plugin Hub</h1>
            </div>
            <nav className="flex space-x-1 bg-gray-100 p-1 rounded-lg">
              <button
                onClick={() => setActiveTab("marketplace")}
                className={`px-4 py-1.5 text-sm font-medium rounded-md transition-all ${
                  activeTab === "marketplace" ? "bg-white text-gray-900 shadow-sm" : "text-gray-500 hover:text-gray-900 hover:bg-gray-200"
                }`}
              >
                Marketplace
              </button>
              <button
                onClick={() => setActiveTab("installed")}
                className={`px-4 py-1.5 text-sm font-medium rounded-md transition-all ${
                  activeTab === "installed" ? "bg-white text-gray-900 shadow-sm" : "text-gray-500 hover:text-gray-900 hover:bg-gray-200"
                }`}
              >
                Installed
              </button>
            </nav>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {loading ? (
          <div className="flex justify-center items-center h-64 text-gray-500">
            <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-indigo-500 mr-3"></div>
            Loading registry...
          </div>
        ) : activeTab === "marketplace" ? (
          <div>
            <h2 className="text-2xl font-bold text-gray-900 mb-6">Available Plugins</h2>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
              {marketplace.map((plugin) => {
                const isInstalled = installed.some((i) => i.id === plugin.id);
                return (
                  <div key={plugin.id} className="bg-white rounded-xl shadow-sm border border-gray-200 p-6 flex flex-col hover:shadow-md transition-shadow">
                    <div className="flex justify-between items-start mb-4">
                      <div>
                        <h3 className="text-lg font-bold text-gray-900">{plugin.name}</h3>
                        <p className="text-sm text-gray-500 font-mono mt-1">{plugin.id} v{plugin.version}</p>
                      </div>
                      <span className="bg-indigo-50 text-indigo-700 text-xs px-2.5 py-0.5 rounded-full font-medium">
                        {plugin.author}
                      </span>
                    </div>
                    <p className="text-gray-600 text-sm mb-6 flex-1">{plugin.description}</p>
                    
                    {isInstalled ? (
                      <button disabled className="w-full bg-gray-100 text-gray-500 py-2 rounded-lg text-sm font-medium border border-gray-200 cursor-not-allowed">
                        Installed
                      </button>
                    ) : (
                      <button 
                        onClick={() => setSelectedPlugin(plugin)}
                        className="w-full bg-indigo-600 hover:bg-indigo-700 text-white py-2 rounded-lg text-sm font-medium transition-colors shadow-sm"
                      >
                        Install
                      </button>
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        ) : (
          <div>
            <h2 className="text-2xl font-bold text-gray-900 mb-6">Installed Plugins</h2>
            {installed.length === 0 ? (
              <div className="text-center py-20 bg-white rounded-xl border border-gray-200 border-dashed">
                <p className="text-gray-500">No plugins installed yet.</p>
                <button onClick={() => setActiveTab("marketplace")} className="mt-4 text-indigo-600 font-medium hover:underline">Browse Marketplace</button>
              </div>
            ) : (
              <div className="space-y-4">
                {installed.map((entry) => (
                  <div key={entry.id} className="bg-white rounded-xl shadow-sm border border-gray-200 p-6 flex items-center justify-between">
                    <div className="flex-1">
                      <div className="flex items-center space-x-3 mb-1">
                        <h3 className="text-lg font-bold text-gray-900">{entry.manifest.name}</h3>
                        <span className={`px-2 py-0.5 text-xs rounded-full font-medium ${entry.is_enabled ? 'bg-green-100 text-green-700' : 'bg-gray-100 text-gray-600'}`}>
                          {entry.is_enabled ? 'Active' : 'Disabled'}
                        </span>
                      </div>
                      <p className="text-sm text-gray-500 font-mono mb-3">{entry.id} v{entry.manifest.version}</p>
                      
                      <div>
                        <span className="text-xs font-semibold text-gray-700 uppercase tracking-wider">Granted Permissions:</span>
                        <div className="flex gap-2 mt-1.5">
                          {entry.granted_permissions.length > 0 ? (
                            entry.granted_permissions.map((p: string) => (
                              <span key={p} className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-purple-50 text-purple-700 border border-purple-100">
                                <svg className="mr-1 h-3 w-3" fill="currentColor" viewBox="0 0 20 20"><path fillRule="evenodd" d="M10 1.944A11.954 11.954 0 012.166 5C2.056 5.642 2 6.319 2 7c0 5.225 3.34 9.67 8 11.317C14.66 16.67 18 12.225 18 7c0-.682-.057-1.358-.166-2.001A11.954 11.954 0 0110 1.944zM11 14a1 1 0 11-2 0 1 1 0 012 0zm0-7a1 1 0 10-2 0v3a1 1 0 102 0V7z" clipRule="evenodd"></path></svg>
                                {p}
                              </span>
                            ))
                          ) : (
                            <span className="text-xs text-gray-400 italic">None required</span>
                          )}
                        </div>
                      </div>
                    </div>
                    
                    <div className="ml-6 flex items-center space-x-4">
                      {/* Toggle Switch */}
                      <button 
                        onClick={() => handleToggle(entry.id)}
                        className={`relative inline-flex h-6 w-11 flex-shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 ease-in-out focus:outline-none ${entry.is_enabled ? 'bg-indigo-600' : 'bg-gray-200'}`}
                      >
                        <span className={`pointer-events-none inline-block h-5 w-5 transform rounded-full bg-white shadow ring-0 transition duration-200 ease-in-out ${entry.is_enabled ? 'translate-x-5' : 'translate-x-0'}`}></span>
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </main>

      {/* Installation Modal */}
      {selectedPlugin && (
        <div className="fixed inset-0 z-50 overflow-y-auto" aria-labelledby="modal-title" role="dialog" aria-modal="true">
          <div className="flex items-end justify-center min-h-screen pt-4 px-4 pb-20 text-center sm:block sm:p-0">
            {/* Background overlay */}
            <div className="fixed inset-0 bg-gray-500 bg-opacity-75 transition-opacity" aria-hidden="true" onClick={() => !installing && setSelectedPlugin(null)}></div>
            <span className="hidden sm:inline-block sm:align-middle sm:h-screen" aria-hidden="true">&#8203;</span>
            
            {/* Modal panel */}
            <div className="inline-block align-bottom bg-white rounded-xl text-left overflow-hidden shadow-xl transform transition-all sm:my-8 sm:align-middle sm:max-w-lg sm:w-full">
              <div className="bg-white px-4 pt-5 pb-4 sm:p-6 sm:pb-4">
                <div className="sm:flex sm:items-start">
                  <div className="mx-auto flex-shrink-0 flex items-center justify-center h-12 w-12 rounded-full bg-indigo-100 sm:mx-0 sm:h-10 sm:w-10">
                    <svg className="h-6 w-6 text-indigo-600" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"></path></svg>
                  </div>
                  <div className="mt-3 text-center sm:mt-0 sm:ml-4 sm:text-left">
                    <h3 className="text-lg leading-6 font-bold text-gray-900" id="modal-title">
                      Install {selectedPlugin.name}
                    </h3>
                    <div className="mt-2">
                      <p className="text-sm text-gray-500">
                        This plugin requires the following permissions to operate. Please review them carefully.
                      </p>
                      <div className="mt-4 bg-gray-50 rounded-lg p-3 border border-gray-200">
                        {selectedPlugin.permissions.length > 0 ? (
                          <ul className="space-y-2">
                            {selectedPlugin.permissions.map((p: string) => (
                              <li key={p} className="flex items-start">
                                <svg className="flex-shrink-0 h-5 w-5 text-yellow-500" fill="currentColor" viewBox="0 0 20 20"><path fillRule="evenodd" d="M8.257 3.099c.765-1.36 2.722-1.36 3.486 0l5.58 9.92c.75 1.334-.213 2.98-1.742 2.98H4.42c-1.53 0-2.493-1.646-1.743-2.98l5.58-9.92zM11 13a1 1 0 11-2 0 1 1 0 012 0zm-1-8a1 1 0 00-1 1v3a1 1 0 002 0V6a1 1 0 00-1-1z" clipRule="evenodd"></path></svg>
                                <span className="ml-2 text-sm text-gray-700 font-medium">{p}</span>
                              </li>
                            ))}
                          </ul>
                        ) : (
                          <span className="text-sm text-green-600 font-medium flex items-center">
                            <svg className="h-5 w-5 mr-1" fill="currentColor" viewBox="0 0 20 20"><path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z" clipRule="evenodd"></path></svg>
                            This plugin requires no special permissions.
                          </span>
                        )}
                      </div>
                    </div>
                  </div>
                </div>
              </div>
              <div className="bg-gray-50 px-4 py-3 sm:px-6 sm:flex sm:flex-row-reverse border-t border-gray-200">
                <button
                  type="button"
                  disabled={installing}
                  onClick={handleInstall}
                  className="w-full inline-flex justify-center rounded-md border border-transparent shadow-sm px-4 py-2 bg-indigo-600 text-base font-medium text-white hover:bg-indigo-700 focus:outline-none sm:ml-3 sm:w-auto sm:text-sm transition-colors"
                >
                  {installing ? 'Installing...' : 'Accept & Install'}
                </button>
                <button
                  type="button"
                  disabled={installing}
                  onClick={() => setSelectedPlugin(null)}
                  className="mt-3 w-full inline-flex justify-center rounded-md border border-gray-300 shadow-sm px-4 py-2 bg-white text-base font-medium text-gray-700 hover:bg-gray-50 focus:outline-none sm:mt-0 sm:ml-3 sm:w-auto sm:text-sm"
                >
                  Cancel
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
