// Runs the separator's graph for graphics cards on WARP, the software card every Windows has, because the test computers have no real one.
//   dml_stand_in model.onnx in out      reads in.NAME for each thing it is asked with, writes out.0, out.1 ...
#include <windows.h>
#include <d3d12.h>
#include <dxgi1_6.h>
#include <wrl/client.h>
#include <psapi.h>
#include <DirectML.h>
#include <atomic>
#include <chrono>
#include <cstdio>
#include <fstream>
#include <string>
#include <thread>
#include <vector>
#include "onnxruntime_cxx_api.h"
#include "dml_provider_factory.h"
using Microsoft::WRL::ComPtr;
static void must(HRESULT r, const char* what) { if (FAILED(r)) { printf("%s: 0x%08lx\n", what, (unsigned long)r); exit(2); } }

static void memory(const char* when) { PROCESS_MEMORY_COUNTERS m{}; GetProcessMemoryInfo(GetCurrentProcess(), &m, sizeof m); printf("memory %s: %.2f GB, most %.2f GB\n", when, m.PagefileUsage / 1e9, m.PeakPagefileUsage / 1e9); fflush(stdout); }

int wmain(int, wchar_t** a) {
    ComPtr<IDXGIFactory4> factory; must(CreateDXGIFactory2(0, IID_PPV_ARGS(&factory)), "factory");
    ComPtr<IDXGIAdapter> warp; must(factory->EnumWarpAdapter(IID_PPV_ARGS(&warp)), "warp");
    ComPtr<ID3D12Device> d3d; must(D3D12CreateDevice(warp.Get(), D3D_FEATURE_LEVEL_11_0, IID_PPV_ARGS(&d3d)), "device");
    D3D12_FEATURE_DATA_D3D12_OPTIONS4 four{}; d3d->CheckFeatureSupport(D3D12_FEATURE_D3D12_OPTIONS4, &four, sizeof four);
    printf("half precision in shaders: %d\n", four.Native16BitShaderOpsSupported);
    D3D12_COMMAND_QUEUE_DESC q{}; q.Type = D3D12_COMMAND_LIST_TYPE_DIRECT; q.Flags = D3D12_COMMAND_QUEUE_FLAG_DISABLE_GPU_TIMEOUT;
    ComPtr<ID3D12CommandQueue> queue; must(d3d->CreateCommandQueue(&q, IID_PPV_ARGS(&queue)), "queue");
    auto create = (HRESULT(WINAPI*)(ID3D12Device*, DML_CREATE_DEVICE_FLAGS, DML_FEATURE_LEVEL, REFIID, void**))GetProcAddress(LoadLibraryW(L"DirectML.dll"), "DMLCreateDevice1");
    ComPtr<IDMLDevice> dml; must(create(d3d.Get(), DML_CREATE_DEVICE_FLAG_NONE, DML_FEATURE_LEVEL_5_0, IID_PPV_ARGS(&dml)), "DirectML");
    try {
        Ort::Env env(ORT_LOGGING_LEVEL_WARNING, "stand-in");
        Ort::SessionOptions o; o.SetExecutionMode(ORT_SEQUENTIAL);
        // the program also turns reuse off, which only Python can say: the switch stands right after the one for patterns
        auto* raw = reinterpret_cast<unsigned char*>(static_cast<OrtSessionOptions*>(o)); std::vector<unsigned char> was(raw, raw + 96); o.DisableMemPattern();
        if (!getenv("REUSE")) { size_t k = 0; while (k < 95 && raw[k] == was[k]) k++; if (k > 94 || was[k] != 1 || raw[k] != 0 || raw[k + 1] != 1) { printf("no switch for reuse\n"); return 2; } raw[k + 1] = 0; }
        const OrtDmlApi* api = nullptr;
        Ort::ThrowOnError(Ort::GetApi().GetExecutionProviderApi("DML", ORT_API_VERSION, reinterpret_cast<const void**>(&api)));
        Ort::ThrowOnError(api->SessionOptionsAppendExecutionProvider_DML1(o, dml.Get(), queue.Get()));
        o.AddConfigEntry("session.disable_cpu_ep_fallback", "1");  // every step has to run on the card
        const char* how = getenv("HOW"); std::string h = how ? how : "alone";  // as the program does
        if (h == "alone") o.AddConfigEntry("ep.dml.disable_graph_fusion", "1");
        if (h == "plain") o.SetGraphOptimizationLevel(ORT_DISABLE_ALL);
        if (getenv("WATCH")) o.EnableProfiling(L"standin/steps");
        Ort::Session s(env, a[1], o);
        memory("opened");
        Ort::AllocatorWithDefaultOptions mem;
        std::vector<Ort::AllocatedStringPtr> kept; std::vector<const char*> names;
        for (size_t k = 0; k < s.GetOutputCount(); k++) { kept.push_back(s.GetOutputNameAllocated(k, mem)); names.push_back(kept.back().get()); }
        std::vector<std::vector<float>> x(s.GetInputCount()); std::vector<Ort::Value> in; std::vector<const char*> asks;
        for (size_t k = 0; k < x.size(); k++) {
            kept.push_back(s.GetInputNameAllocated(k, mem)); asks.push_back(kept.back().get());
            auto shape = s.GetInputTypeInfo(k).GetTensorTypeAndShapeInfo().GetShape();
            size_t n = 1; for (auto d : shape) n *= d;
            x[k].resize(n);
            std::ifstream f(std::wstring(a[2]) + L"." + std::wstring(asks[k], asks[k] + strlen(asks[k])), std::ios::binary);
            if (!f.read((char*)x[k].data(), n * 4)) { printf("no %s\n", asks[k]); return 2; }
            in.push_back(Ort::Value::CreateTensor<float>(Ort::MemoryInfo::CreateCpu(OrtArenaAllocator, OrtMemTypeDefault), x[k].data(), n, shape.data(), shape.size()));
        }
        auto t = std::chrono::steady_clock::now();
        std::atomic<bool> over{false}; std::thread watch;
        if (getenv("WATCH")) watch = std::thread([&] {  // memory against the time the profile counts in
            std::ofstream f("standin/memory.txt");
            while (!over) {
                PROCESS_MEMORY_COUNTERS m{}; GetProcessMemoryInfo(GetCurrentProcess(), &m, sizeof m);
                f << std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::high_resolution_clock::now().time_since_epoch()).count() - (long long)(s.GetProfilingStartTimeNs() / 1000) << " " << m.PagefileUsage / 1000000 << "\n";
                Sleep(4);
            }
        });
        std::vector<Ort::Value> y; std::string wrong;
        try { y = s.Run(Ort::RunOptions{nullptr}, asks.data(), in.data(), in.size(), names.data(), names.size()); } catch (const std::exception& e) { wrong = e.what(); }
        over = true; if (watch.joinable()) { watch.join(); s.EndProfilingAllocated(mem); }
        if (wrong.size()) throw std::runtime_error(wrong);
        printf("run %.1f s\n", std::chrono::duration<double>(std::chrono::steady_clock::now() - t).count());
        memory("done");
        for (size_t k = 0; k < y.size(); k++) {
            auto about = y[k].GetTensorTypeAndShapeInfo();
            size_t size = about.GetElementCount() * (about.GetElementType() == ONNX_TENSOR_ELEMENT_DATA_TYPE_FLOAT16 ? 2 : 4);
            std::ofstream(std::wstring(a[3]) + L"." + std::to_wstring(k), std::ios::binary).write((const char*)y[k].GetTensorRawData(), size);
        }
    } catch (const std::exception& e) { memory("failed"); printf("%.300s\n", e.what()); return 3; }
}
