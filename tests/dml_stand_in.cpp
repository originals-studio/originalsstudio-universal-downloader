// Runs the separator's graph for graphics cards on WARP, the software card every Windows has, because the test computers have no real one.
//   dml_stand_in model.onnx in.f32 out.f32 FRAMES
#include <windows.h>
#include <d3d12.h>
#include <dxgi1_6.h>
#include <wrl/client.h>
#include <DirectML.h>
#include <chrono>
#include <cstdio>
#include <fstream>
#include <string>
#include <vector>
#include "onnxruntime_cxx_api.h"
#include "dml_provider_factory.h"
using Microsoft::WRL::ComPtr;
static void must(HRESULT r, const char* what) { if (FAILED(r)) { printf("%s: 0x%08lx\n", what, (unsigned long)r); exit(2); } }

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
        Ort::SessionOptions o; o.DisableMemPattern(); o.SetExecutionMode(ORT_SEQUENTIAL);
        const OrtDmlApi* api = nullptr;
        Ort::ThrowOnError(Ort::GetApi().GetExecutionProviderApi("DML", ORT_API_VERSION, reinterpret_cast<const void**>(&api)));
        Ort::ThrowOnError(api->SessionOptionsAppendExecutionProvider_DML1(o, dml.Get(), queue.Get()));
        o.AddConfigEntry("session.disable_cpu_ep_fallback", "1");  // every step has to run on the card
        const char* how = getenv("HOW"); std::string h = how ? how : "alone";  // as the program does
        if (h == "alone") o.AddConfigEntry("ep.dml.disable_graph_fusion", "1");
        if (h == "plain") o.SetGraphOptimizationLevel(ORT_DISABLE_ALL);
        Ort::Session s(env, a[1], o);
        int64_t frames = _wtoi(a[4]), shape[2] = {frames, 4100};
        std::vector<float> x(frames * 4100);
        std::ifstream(a[2], std::ios::binary).read((char*)x.data(), x.size() * 4);
        auto in = Ort::Value::CreateTensor<float>(Ort::MemoryInfo::CreateCpu(OrtArenaAllocator, OrtMemTypeDefault), x.data(), x.size(), shape, 2);
        Ort::AllocatorWithDefaultOptions mem;
        std::vector<Ort::AllocatedStringPtr> kept; std::vector<const char*> names;
        for (size_t k = 0; k < s.GetOutputCount(); k++) { kept.push_back(s.GetOutputNameAllocated(k, mem)); names.push_back(kept.back().get()); }
        const char* i[] = {"sound"};
        auto t = std::chrono::steady_clock::now();
        auto y = s.Run(Ort::RunOptions{nullptr}, i, &in, 1, names.data(), names.size());
        printf("run %.1f s\n", std::chrono::duration<double>(std::chrono::steady_clock::now() - t).count());
        for (size_t k = 0; k < y.size(); k++) {
            auto about = y[k].GetTensorTypeAndShapeInfo();
            size_t size = about.GetElementCount() * (about.GetElementType() == ONNX_TENSOR_ELEMENT_DATA_TYPE_FLOAT16 ? 2 : 4);
            std::ofstream(std::wstring(a[3]) + L"." + std::to_wstring(k), std::ios::binary).write((const char*)y[k].GetTensorRawData(), size);
        }
    } catch (const std::exception& e) { printf("%s\n", e.what()); return 3; }
}
