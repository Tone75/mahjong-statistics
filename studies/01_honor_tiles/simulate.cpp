// g++ -O3 -std=c++17 simulate.cpp -o simulate
// ./simulate [hands=1000000] [seed=20261206] [output_directory=.]
// gzip -dc prior_hands.csv.gz | ./simulate --replay [output_directory=.]
// ./simulate --exact-five [output_directory=.]
#include <algorithm>
#include <array>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <numeric>
#include <random>
#include <sstream>
#include <stdexcept>
#include <string>
#include <tuple>
#include <vector>

using Hand = std::array<int, 34>;
using Costs = std::array<unsigned char, 10>;
using Signature = std::array<int, 4>;  // number of single, double, triple, quadruple honors
constexpr unsigned char inf = 48;
constexpr int slot(int melds, int pair) { return 2 * melds + pair; }

struct BlockTable {
    int ranks;
    std::array<int, 10> power{};
    std::vector<Costs> costs;

    BlockTable(int width, bool sequences) : ranks(width) {
        power[0] = 1;
        for (int i = 0; i < ranks; ++i) power[i + 1] = power[i] * 5;
        Costs unreachable;
        unreachable.fill(inf);
        costs.assign(power[ranks], unreachable);

        // Enumerate every legal target consisting of m melds and p pairs.
        using Meld = std::array<int, 3>;
        std::vector<Meld> groups;
        for (int i = 0; i < ranks; ++i) groups.push_back({i, i, i});
        if (sequences) {
            for (int i = 0; i + 2 < ranks; ++i) groups.push_back({i, i+1, i+2});
        }
        std::array<int, 9> freq{};
        auto enumerate = [&](auto&& self, int start, int m, int p, int key) -> void {
            costs[key][slot(m, p)] = 0;
            if (m == 4) return;
            for (int g = start; g < static_cast<int>(groups.size()); ++g) {
                const auto& triple = groups[g];
                bool valid = true;
                int next = key;
                for (int rank : triple) {
                    if (++freq[rank] > 4) valid = false;
                    next += power[rank];
                }
                if (valid) self(self, g, m + 1, p, next);
                for (int rank : triple) --freq[rank];
            }
        };
        enumerate(enumerate, 0, 0, 0, 0);
        for (int pair = 0; pair < ranks; ++pair) {
            freq[pair] = 2;
            enumerate(enumerate, 0, 0, 1, 2 * power[pair]);
            freq[pair] = 0;
        }

        // Coordinatewise distance transform. Surplus tiles cost nothing, while
        // missing one target tile costs one. Each sweep fixes one coordinate.
        for (int rank = 0; rank < ranks; ++rank) {
            const int step = power[rank];
            for (int base = 0; base < power[ranks]; base += 5 * step) {
                for (int offset = 0; offset < step; ++offset) {
                    int key = base + offset;
                    for (int v = 1; v <= 4; ++v) {
                        key += step;
                        for (int s = 0; s < 10; ++s) {
                            costs[key][s] = std::min(costs[key][s], costs[key-step][s]);
                        }
                    }
                    for (int v = 3; v >= 0; --v) {
                        key -= step;
                        for (int s = 0; s < 10; ++s) {
                            costs[key][s] = std::min<int>(costs[key][s], 1 + costs[key+step][s]);
                        }
                    }
                }
            }
        }
    }
    const Costs& operator()(const Hand& hand, int first) const {
        int key = 0;
        for (int i = ranks - 1; i >= 0; --i) key = key * 5 + hand[first+i];
        return costs[key];
    }
};

Costs combine(const Costs& a, const Costs& b) {
    Costs result;
    result.fill(inf);
    for (int m = 0; m <= 4; ++m) {
        for (int left = 0; left <= m; ++left) {
            const int right = m - left;
            result[slot(m, 0)] = std::min<int>(result[slot(m, 0)],
                                                a[slot(left, 0)] + b[slot(right, 0)]);
            result[slot(m, 1)] = std::min({int(result[slot(m, 1)]),
                                            a[slot(left, 1)] + b[slot(right, 0)],
                                            a[slot(left, 0)] + b[slot(right, 1)]});
        }
    }
    return result;
}

struct Score {
    int normal;
    int seven;
    int orphans;
    int best() const { return std::min({normal, seven, orphans}); }
};

bool is_orphan(int i) {
    return i >= 27 || i % 9 == 0 || i % 9 == 8;
}

int normal_shanten(const Costs& numbered, const Costs& honor_cost) {
    int distance = inf;
    for (int m = 0; m <= 4; ++m) {
        for (int p = 0; p <= 1; ++p) {
            distance = std::min(distance, numbered[slot(m, p)] + honor_cost[slot(4-m, 1-p)]);
        }
    }
    return distance - 1;
}

Score score(const Hand& h, const BlockTable& suit, const BlockTable& honors) {
    const Costs numbered = combine(combine(suit(h, 0), suit(h, 9)), suit(h, 18));
    const int normal = normal_shanten(numbered, honors(h, 27));
    int distinct = 0, pairs = 0, orphan_types = 0;
    bool orphan_pair = false;
    for (int i = 0; i < 34; ++i) {
        distinct += h[i] > 0;
        pairs += h[i] >= 2;
        if (is_orphan(i)) {
            orphan_types += h[i] > 0;
            orphan_pair = orphan_pair || h[i] >= 2;
        }
    }
    return {normal, 6 - pairs + std::max(0, 7 - distinct), 13 - orphan_types - orphan_pair};
}

// Independent recognizer. For any 13-tile hand, distance zero must agree
// with the existence of at least one legal draw producing a winning hand.
bool complete_melds(Hand& h) {
    int i = 0;
    while (i < 34 && h[i] == 0) ++i;
    if (i == 34) return true;
    if (h[i] >= 3) {
        h[i] -= 3;
        const bool ok = complete_melds(h);
        h[i] += 3;
        if (ok) return true;
    }
    if (i < 27 && i % 9 <= 6 && h[i+1] && h[i+2]) {
        --h[i]; --h[i+1]; --h[i+2];
        const bool ok = complete_melds(h);
        ++h[i]; ++h[i+1]; ++h[i+2];
        if (ok) return true;
    }
    return false;
}

bool wins(Hand& h) {
    int pairs = 0, orphan_types = 0, orphan_tiles = 0;
    for (int i = 0; i < 34; ++i) {
        pairs += h[i] == 2;
        if (is_orphan(i)) {
            orphan_types += h[i] > 0;
            orphan_tiles += h[i];
        }
    }
    if (pairs == 7 || (orphan_types == 13 && orphan_tiles == 14)) return true;
    for (int i = 0; i < 34; ++i) {
        if (h[i] < 2) continue;
        h[i] -= 2;
        const bool ok = complete_melds(h);
        h[i] += 2;
        if (ok) return true;
    }
    return false;
}

bool has_wait(Hand h) {
    for (int i = 0; i < 34; ++i) {
        if (h[i] == 4) continue;
        ++h[i];
        const bool ok = wins(h);
        --h[i];
        if (ok) return true;
    }
    return false;
}

void verify(const BlockTable& suits, const BlockTable& honors) {
    auto check = [&](std::initializer_list<int> tiles, int expected) {
        Hand h{};
        for (int i : tiles) ++h.at(i);
        if (tiles.size() != 13 || score(h, suits, honors).best() != expected ||
            has_wait(h) != (expected == 0)) {
            throw std::runtime_error("fixture failed");
        }
    };
    check({0,1,2,9,10,11,18,19,20,27,27,27,28}, 0);       // pair wait
    check({27,27,28,28,29,29,30,30,31,31,32,32,33}, 0);   // seven pairs
    check({0,8,9,17,18,26,27,28,29,30,31,32,33}, 0);      // 13 orphans
    check({27,27,27,27,28,28,28,29,29,29,30,30,30}, 1);   // impossible fifth copy
    // Article examples: the suited tiles are fixed within each pair.
    check({0,1,2,12,13,14,24,25,27,28,29,30,31}, 3);
    check({0,1,2,12,13,14,24,25,27,28,31,31,31}, 1);
    check({0,0,8,9,17,18,26,26,27,28,29,30,31}, 1);
    check({0,0,8,9,17,18,26,26,27,28,31,31,31}, 3);
}

class Dealer {
    std::mt19937_64 random;
    std::uint64_t uniform(std::uint64_t bound) {
        // Reject the short initial interval to ensure exact uniformity.
        const std::uint64_t threshold = (std::uint64_t{0} - bound) % bound;
        std::uint64_t word;
        do { word = random(); } while (word < threshold);
        return word % bound;
    }
public:
    explicit Dealer(std::uint64_t seed) : random(seed) {}
    Hand operator()() {
        std::array<int, 136> wall;
        std::iota(wall.begin(), wall.end(), 0);
        Hand h{};
        for (int j = 0; j < 13; ++j) {
            const int next = j + static_cast<int>(uniform(136-j));
            std::swap(wall[j], wall[next]);
            ++h[wall[j] / 4];
        }
        return h;
    }
};

struct Summary {
    std::uint64_t n = 0, sum = 0, sum_sq = 0, normal_sum = 0, seven_sum = 0, orphan_sum = 0;
    std::uint64_t special_improves = 0, seven_best = 0, orphan_best = 0;
    std::array<std::uint64_t, 14> shanten{};
    void add(const Score& s) {
        const int x = s.best();
        ++n;
        sum += x;
        sum_sq += x*x;
        normal_sum += s.normal;
        seven_sum += s.seven;
        orphan_sum += s.orphans;
        special_improves += x < s.normal;
        seven_best += x == s.seven;
        orphan_best += x == s.orphans;
        ++shanten.at(x);
    }
};

void header(std::ostream& out) {
    out << "n,sum_shanten,sum_shanten_sq,sum_normal,sum_seven_pairs,sum_orphans,"
           "special_strict_improvement,seven_pairs_tied_or_best,orphans_tied_or_best";
    for (int x = 0; x < 14; ++x) out << ",shanten_" << x;
    out << '\n';
}

void row(std::ostream& out, const Summary& s) {
    out << s.n << ',' << s.sum << ',' << s.sum_sq << ',' << s.normal_sum << ','
        << s.seven_sum << ',' << s.orphan_sum << ',' << s.special_improves << ','
        << s.seven_best << ',' << s.orphan_best;
    for (auto v : s.shanten) out << ',' << v;
    out << '\n';
}

// All eight-tile numbered portions, shared across the six honor patterns.
// For honors the tile identities are immaterial: all seven can make pairs
// and triplets, none form sequences, and each is an orphan.
void exact_five(const BlockTable& suits, const BlockTable& honors, const std::filesystem::path& dir) {
    struct Pattern {
        std::string name;
        Costs block;
        int distinct = 0, pairs = 0;
    };
    std::array<Pattern, 6> patterns{};
    const std::array<std::string, 6> names{"11111", "2111", "221", "311", "32", "41"};
    for (int j = 0; j < 6; ++j) {
        auto& p = patterns[j];
        p.name = names[j];
        p.distinct = static_cast<int>(p.name.size());
        Hand h{};
        for (int i = 0; i < p.distinct; ++i) {
            h[27+i] = p.name[i] - '0';
            p.pairs += h[27+i] >= 2;
        }
        p.block = honors(h, 27);
    }
    using Count = std::uint64_t;
    using Histogram = std::array<Count, 27>;  // index is signed difference + 13
    struct Comparison { Histogram best{}, normal{}, seven{}, orphans{}; };
    std::array<std::array<Comparison, 6>, 6> comparisons{};
    std::array<std::array<Count,14>,6> best_hist{}, normal_hist{}, seven_hist{}, orphans_hist{};
    // Which numbered terminal structures permit five distinct honors to beat 3+1+1?
    struct Reversal { Count total = 0, reverse = 0, orphans_only = 0; };
    std::array<Reversal,7> reversal_by_terminal_types{};
    Count bodies = 0, total_weight = 0;
    Hand h{};
    constexpr int choose4[] = {1,4,6,4,1};

    // Visit exactly one multiplicity vector for each numbered portion.
    // Each contributes product_t C(4, h_t) distinguishable physical draws.
    auto visit = [&](auto&& self, int next_rank, int remaining, int distinct, int pairs,
                     int orphan_types, bool orphan_pair, Count weight) -> void {
        if (remaining > 0) {
            for (int rank = next_rank; rank < 27; ++rank) {
                const bool orphan = is_orphan(rank);
                for (int n = 1; n <= std::min(4, remaining); ++n) {
                    h[rank] = n;
                    self(self, rank + 1, remaining - n, distinct + 1, pairs + (n >= 2),
                         orphan_types + orphan, orphan_pair || (orphan && n >= 2),
                         weight * choose4[n]);
                }
                h[rank] = 0;
            }
            return;
        }
        ++bodies;
        total_weight += weight;
        const Costs numbered = combine(combine(suits(h, 0), suits(h, 9)), suits(h, 18));
        std::array<Score,6> scores;
        for (int j = 0; j < 6; ++j) {
            const auto& p = patterns[j];
            scores[j] = {normal_shanten(numbered, p.block),
                         6 - pairs - p.pairs + std::max(0, 7-distinct-p.distinct),
                         13 - orphan_types - p.distinct - (orphan_pair || p.pairs > 0)};
            best_hist[j][scores[j].best()] += weight;
            normal_hist[j][scores[j].normal] += weight;
            seven_hist[j][scores[j].seven] += weight;
            orphans_hist[j][scores[j].orphans] += weight;
        }
        auto& rev = reversal_by_terminal_types[orphan_types];
        rev.total += weight;
        if (scores[0].best() < scores[3].best()) {
            rev.reverse += weight;
            if (scores[0].orphans < std::min(scores[0].normal, scores[0].seven)) {
                rev.orphans_only += weight;
            }
        }
        for (int i = 0; i < 6; ++i) for (int j = i+1; j < 6; ++j) {
            auto& c = comparisons[i][j];
            c.best[13 + scores[i].best() - scores[j].best()] += weight;
            c.normal[13 + scores[i].normal - scores[j].normal] += weight;
            c.seven[13 + scores[i].seven - scores[j].seven] += weight;
            c.orphans[13 + scores[i].orphans - scores[j].orphans] += weight;
        }
    };
    visit(visit, 0, 8, 0, 0, 0, false, 1);
    Count denominator = 1;
    for (int k = 1; k <= 8; ++k) denominator = denominator * (109-k) / k;
    if (total_weight != denominator) throw std::runtime_error("numbered hand count mismatch");
    std::ofstream marg(dir / "exact_five_by_pattern.csv");
    marg << "pattern,shanten,best,normal,seven_pairs,orphans\n";
    for (int j = 0; j < 6; ++j) for (int s = 0; s < 14; ++s) {
        marg << names[j] << ',' << s << ',' << best_hist[j][s] << ',' << normal_hist[j][s]
             << ',' << seven_hist[j][s] << ',' << orphans_hist[j][s] << '\n';
    }
    std::ofstream paired(dir / "exact_five_paired.csv");
    paired << "pattern_a,pattern_b,shanten_a_minus_b,best,normal,seven_pairs,orphans\n";
    for (int i = 0; i < 6; ++i) for (int j = i+1; j < 6; ++j) {
        const auto& c = comparisons[i][j];
        for (int d = 0; d < 27; ++d) {
            if (c.best[d] || c.normal[d] || c.seven[d] || c.orphans[d]) {
                paired << names[i] << ',' << names[j] << ',' << (d-13) << ',' << c.best[d]
                       << ',' << c.normal[d] << ',' << c.seven[d] << ',' << c.orphans[d] << '\n';
            }
        }
    }
    std::ofstream reversals(dir / "exact_five_reversals.csv");
    reversals << "numbered_terminal_types,total,all_distinct_beats_triplet,of_which_orphans_strictly_best\n";
    for (int t = 0; t <= 6; ++t) {
        const auto& r = reversal_by_terminal_types[t];
        reversals << t << ',' << r.total << ',' << r.reverse << ',' << r.orphans_only << '\n';
    }
    if (!marg || !paired || !reversals) throw std::runtime_error("failed to export exact results");
    std::cout << "exact_five numbered_multisets=" << bodies << " physical_deals=" << total_weight << "\n";
}

// Format of the original RiichiEnv opening-hands data.
// Replay checks the source record sequence, physical tile IDs and honor count.
bool read_deal(std::istream& input, std::uint64_t sample_id, Hand& h) {
    std::string line;
    if (!std::getline(input, line)) {
        if (!input.eof()) throw std::runtime_error("failed to read a replay row");
        return false;
    }
    std::replace(line.begin(), line.end(), ',', ' ');
    std::istringstream fields(line);
    std::uint64_t id, seed;
    int player, k;
    if (!(fields >> id >> seed >> player >> k) || id != sample_id) {
        throw std::runtime_error("invalid replay row identifier");
    }
    std::array<bool, 136> used{};
    int actual_k = 0;
    for (int j = 0; j < 13; ++j) {
        int tile;
        if (!(fields >> tile) || tile < 0 || tile >= 136 || used[tile]) {
            throw std::runtime_error("missing, invalid or duplicate physical tile ID");
        }
        used[tile] = true;
        ++h[tile / 4];
        actual_k += tile >= 108;
    }
    std::string extra;
    if (actual_k != k || fields >> extra) throw std::runtime_error("invalid replay row");
    return true;
}

void check_replay_header(std::istream& input) {
    std::string expected = "sample_id,seed,player_id,honor_count";
    for (int j = 1; j <= 13; ++j) {
        expected += std::string(",tile_") + (j < 10 ? "0" : "") + std::to_string(j);
    }
    std::string header;
    std::getline(input, header);
    if (!header.empty() && header.back() == '\r') header.pop_back();
    if (header != expected) throw std::runtime_error("unknown replay header");
}

int main(int argc, char** argv) {
    if (argc > 1 && std::string(argv[1]) == "--exact-five") {
        const std::filesystem::path dir = argc > 2 ? argv[2] : ".";
        std::filesystem::create_directories(dir);
        const BlockTable suits(9, true), honors(7, false);
        verify(suits, honors);
        exact_five(suits, honors, dir);
        return 0;
    }
    const bool replay = argc > 1 && std::string(argv[1]) == "--replay";
    const auto requested = !replay && argc > 1 ? std::stoull(argv[1]) : 1000000ULL;
    const auto seed = !replay && argc > 2 ? std::stoull(argv[2]) : 20261206ULL;
    const int dir_arg = replay ? 2 : 3;
    const std::filesystem::path dir = argc > dir_arg ? argv[dir_arg] : ".";
    const std::string prefix = replay ? "replay" : "simulation";
    if (replay) check_replay_header(std::cin);
    std::filesystem::create_directories(dir);
    const BlockTable suits(9, true), honors(7, false);
    verify(suits, honors);
    Dealer draw(seed);
    std::array<Summary, 14> by_k{};
    // Seven honor types, with at most 6 pairs, 4 triplets or 3 quads in 13 tiles.
    std::vector<Summary> by_form(8 * 7 * 5 * 4);
    auto index = [](const Signature& q) { return ((q[0] * 7 + q[1]) * 5 + q[2]) * 4 + q[3]; };
    std::uint64_t waits_checked = 0;
    std::uint64_t hands = 0;
    while (replay || hands < requested) {
        Hand h{};
        if (replay) {
            if (!read_deal(std::cin, hands, h)) break;
        } else {
            h = draw();
        }
        const Score s = score(h, suits, honors);
        if (hands < 10000 || s.best() == 0) {
            if (has_wait(h) != (s.best() == 0)) throw std::runtime_error("wait check failed");
            ++waits_checked;
        }
        int k = 0;
        Signature q{};
        for (int i = 27; i < 34; ++i) {
            k += h[i];
            if (h[i] > 0) ++q.at(h[i]-1);
        }
        by_k[k].add(s);
        by_form.at(index(q)).add(s);
        ++hands;
    }
    std::ofstream counts(dir / (prefix + "_by_count.csv"));
    if (!counts) throw std::runtime_error("opening count output failed");
    counts << "honor_count,";
    header(counts);
    for (int k = 0; k <= 13; ++k) {
        counts << k << ',';
        row(counts, by_k[k]);
    }
    std::ofstream patterns(dir / (prefix + "_by_pattern.csv"));
    if (!patterns) throw std::runtime_error("opening pattern output failed");
    patterns << "honor_count,single_types,pair_types,triplet_types,quad_types,";
    header(patterns);
    for (int a = 0; a < 8; ++a) for (int b = 0; b < 7; ++b)
    for (int c = 0; c < 5; ++c) for (int d = 0; d < 4; ++d) {
        const auto& s = by_form[index({a,b,c,d})];
        if (s.n == 0) continue;
        patterns << a+2*b+3*c+4*d << ',' << a << ',' << b << ',' << c << ',' << d << ',';
        row(patterns, s);
    }
    std::cout << "source=" << prefix << " hands=" << hands;
    if (!replay) std::cout << " seed=" << seed;
    std::cout << " independent_wait_checks="
              << waits_checked << " fixtures=8 OK\n";
}
