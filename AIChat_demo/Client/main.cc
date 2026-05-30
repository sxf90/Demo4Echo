
#include <iostream>
#include <stdexcept>
#include <fstream>

#include "Application/Application.h"

#ifdef __arm__
#include <json/json.h>
#else
#include <jsoncpp/json/json.h>
#endif

#define CONFIG_FILE_PATH "/etc/echo-mate/config.json"

void print_usage(const char* progname) {
    std::cout << "Usage: " << progname << " [config_file_path]" << std::endl;
    std::cout << "   or: " << progname << " <server_address> <port> <token>" << std::endl;
    std::cout << "\nDefault config path: " << CONFIG_FILE_PATH << std::endl;
}

bool load_config_file(const std::string& path, std::string& address, int& port,
                      std::string& token, std::string& deviceId, std::string& api_key,
                      int& protocolVersion, int& sample_rate, int& channels, int& frame_duration) {
    std::ifstream file(path);
    if (!file.is_open()) {
        return false;
    }

    Json::Value root;
    Json::Reader reader;
    if (!reader.parse(file, root)) {
        std::cerr << "Failed to parse config file: " << path << std::endl;
        return false;
    }

    if (root.isMember("server") && root["server"].isObject()) {
        const Json::Value& server = root["server"];
        address = server.get("address", address).asString();
        port = server.get("port", port).asInt();
        token = server.get("token", token).asString();
    }

    deviceId = root.get("device_id", deviceId).asString();
    api_key = root.get("api_key", api_key).asString();
    protocolVersion = root.get("protocol_version", protocolVersion).asInt();

    if (root.isMember("audio") && root["audio"].isObject()) {
        const Json::Value& audio = root["audio"];
        sample_rate = audio.get("sample_rate", sample_rate).asInt();
        channels = audio.get("channels", channels).asInt();
        frame_duration = audio.get("frame_duration", frame_duration).asInt();
    }

    std::cout << "Config loaded from: " << path << std::endl;
    std::cout << "  Server: " << address << ":" << port << std::endl;
    return true;
}

int main(int argc, char* argv[]) {
    try {
        // Defaults
        std::string address = "192.168.1.100";
        int port = 8000;
        std::string token = "123456";
        std::string deviceId = "00:11:22:33:44:55";
        std::string aliyun_api_key = "";
        int protocolVersion = 2;
        int sample_rate = 16000;
        int channels = 1;
        int frame_duration = 40;

        bool config_loaded = false;

        if (argc == 2) {
            // Single argument: treat as config file path
            config_loaded = load_config_file(argv[1], address, port, token,
                                             deviceId, aliyun_api_key, protocolVersion,
                                             sample_rate, channels, frame_duration);
            if (!config_loaded) {
                std::cerr << "Failed to load config: " << argv[1] << std::endl;
                return EXIT_FAILURE;
            }
        } else if (argc >= 4) {
            // Legacy mode: command line arguments
            address = argv[1];
            port = std::stoi(argv[2]);
            token = argv[3];
            config_loaded = true;
        } else {
            // Try default config file
            config_loaded = load_config_file(CONFIG_FILE_PATH, address, port, token,
                                             deviceId, aliyun_api_key, protocolVersion,
                                             sample_rate, channels, frame_duration);
            if (!config_loaded) {
                print_usage(argv[0]);
                return EXIT_FAILURE;
            }
        }

        Application app(address, port, token, deviceId, aliyun_api_key,
                        protocolVersion, sample_rate, channels, frame_duration);
        app.Run();

    } catch (const std::exception& e) {
        std::cerr << "Error: " << e.what() << std::endl;
        print_usage(argv[0]);
        return EXIT_FAILURE;
    }

    return EXIT_SUCCESS;
}