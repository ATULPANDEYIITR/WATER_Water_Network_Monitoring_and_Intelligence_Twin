#include <algorithm>
#include <cmath>
#include <exception>
#include <fstream>
#include <iostream>
#include <queue>
#include <sstream>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

namespace {
struct Node {
    std::string id;
    std::string name;
    std::string kind;
};

std::string trim(const std::string& value) {
    const auto first = value.find_first_not_of(" \t\r\n");
    if (first == std::string::npos) return "";
    const auto last = value.find_last_not_of(" \t\r\n");
    return value.substr(first, last - first + 1);
}

std::vector<std::string> split_csv_row(const std::string& line) {
    std::vector<std::string> fields;
    std::stringstream stream(line);
    std::string field;
    while (std::getline(stream, field, ',')) fields.push_back(trim(field));
    if (!line.empty() && line.back() == ',') fields.emplace_back();
    return fields;
}

double parse_positive_number(const std::string& value, const std::string& context) {
    std::size_t consumed = 0;
    double parsed = 0.0;
    try {
        parsed = std::stod(value, &consumed);
    } catch (const std::exception&) {
        throw std::runtime_error(context + " must be a finite positive number");
    }
    if (consumed != value.size() || !std::isfinite(parsed) || parsed <= 0.0) {
        throw std::runtime_error(context + " must be a finite positive number");
    }
    return parsed;
}

std::vector<std::vector<std::string>> read_csv(const std::string& path, const std::string& expected_header) {
    std::ifstream input(path);
    if (!input) throw std::runtime_error("cannot open CSV file: " + path);
    std::string line;
    if (!std::getline(input, line)) throw std::runtime_error("CSV file is empty: " + path);
    if (trim(line) != expected_header) {
        throw std::runtime_error("unexpected CSV header in " + path + "; expected: " + expected_header);
    }
    std::vector<std::vector<std::string>> rows;
    std::size_t line_number = 1;
    while (std::getline(input, line)) {
        ++line_number;
        const std::string cleaned = trim(line);
        if (cleaned.empty() || cleaned.front() == '#') continue;
        auto fields = split_csv_row(line);
        if (fields.size() != static_cast<std::size_t>(std::count(expected_header.begin(), expected_header.end(), ',') + 1)) {
            throw std::runtime_error(path + ":" + std::to_string(line_number) + " has the wrong number of columns");
        }
        rows.push_back(std::move(fields));
    }
    return rows;
}

int run(const std::string& nodes_path, const std::string& pipes_path) {
    const auto node_rows = read_csv(nodes_path, "id,name,kind");
    const auto pipe_rows = read_csv(pipes_path, "id,from_node,to_node,length_m,diameter_mm");
    if (node_rows.empty()) throw std::runtime_error("at least one node is required");

    std::unordered_map<std::string, Node> nodes;
    for (const auto& row : node_rows) {
        const auto& id = row[0];
        if (id.empty() || row[1].empty()) throw std::runtime_error("node id and name must not be empty");
        if (row[2] != "reservoir" && row[2] != "tank" && row[2] != "junction") {
            throw std::runtime_error("node " + id + " has an unsupported kind");
        }
        if (!nodes.emplace(id, Node{id, row[1], row[2]}).second) {
            throw std::runtime_error("duplicate node id: " + id);
        }
    }

    std::unordered_set<std::string> pipe_ids;
    std::unordered_map<std::string, std::vector<std::string>> adjacency;
    for (const auto& entry : nodes) adjacency.emplace(entry.first, std::vector<std::string>{});
    for (const auto& row : pipe_rows) {
        const auto& id = row[0];
        const auto& from = row[1];
        const auto& to = row[2];
        if (id.empty() || from.empty() || to.empty()) throw std::runtime_error("pipe id and endpoints must not be empty");
        if (!pipe_ids.insert(id).second) throw std::runtime_error("duplicate pipe id: " + id);
        if (from == to) throw std::runtime_error("pipe " + id + " cannot connect a node to itself");
        if (nodes.find(from) == nodes.end() || nodes.find(to) == nodes.end()) {
            throw std::runtime_error("pipe " + id + " references an unknown node");
        }
        (void)parse_positive_number(row[3], "pipe " + id + " length_m");
        (void)parse_positive_number(row[4], "pipe " + id + " diameter_mm");
        adjacency[from].push_back(to);
        adjacency[to].push_back(from);
    }

    std::unordered_set<std::string> visited;
    std::size_t components = 0;
    std::size_t isolated_nodes = 0;
    for (const auto& entry : nodes) {
        if (adjacency[entry.first].empty()) ++isolated_nodes;
        if (visited.count(entry.first)) continue;
        ++components;
        std::queue<std::string> pending;
        pending.push(entry.first);
        visited.insert(entry.first);
        while (!pending.empty()) {
            const auto current = pending.front();
            pending.pop();
            for (const auto& neighbor : adjacency[current]) {
                if (visited.insert(neighbor).second) pending.push(neighbor);
            }
        }
    }

    const bool connected = components == 1 && isolated_nodes == 0;
    std::cout << "Water network topology check: " << (connected ? "VALID" : "WARNING") << '\n';
    std::cout << "Nodes: " << nodes.size() << " | Pipes: " << pipe_ids.size()
              << " | Connected components: " << components
              << " | Isolated nodes: " << isolated_nodes << '\n';
    if (!connected) {
        std::cout << "Review disconnected or isolated network nodes before using this topology.\n";
        return 2;
    }
    return 0;
}
}  // namespace

int main(int argc, char* argv[]) {
    if (argc != 3) {
        std::cerr << "Usage: water_topology_check <nodes.csv> <pipes.csv>\n";
        return 64;
    }
    try {
        return run(argv[1], argv[2]);
    } catch (const std::exception& error) {
        std::cerr << "error: " << error.what() << '\n';
        return 1;
    }
}
