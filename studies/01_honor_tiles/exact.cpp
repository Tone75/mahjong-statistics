// Exact distribution of 13-tile riichi shanten, grouped by honor multiplicities.
// Build: c++ -O3 -std=c++17 exact.cpp -o exact
// Run:   ./exact > exact_distribution.csv
//        ./exact paired > paired_h5.csv
//        ./exact families > form_distributions.csv
#include <algorithm>
#include <array>
#include <cstdint>
#include <iostream>
#include <map>
#include <string>
#include <numeric>
#include <stdexcept>
#include <unordered_map>
#include <vector>

namespace {
constexpr int hand = 13;
using Count = std::uint64_t;
using Distance = std::array<unsigned char, 10>;  // no head, then one head; 0..4 melds
constexpr std::array<int, 5> choose4{1,4,6,4,1};
struct Profile {
    Distance dist{};
    unsigned char unique{}, pairs{}, terminals{}, terminal_pair{};
    bool operator==(const Profile& p) const {
        return dist == p.dist && unique == p.unique && pairs == p.pairs &&
               terminals == p.terminals && terminal_pair == p.terminal_pair;
    }
};
struct Hash {
    std::size_t operator()(const Profile& p) const {
        std::uint64_t h = 0;
        for (auto d : p.dist) h = (h << 4) | d;
        h = (h << 3) | p.unique;
        h = (h << 3) | p.pairs;
        h = (h << 4) | p.terminals;
        return (h << 1) | p.terminal_pair;
    }
};
using Bins = std::array<std::unordered_map<Profile,Count,Hash>, hand+1>;
using HonorShape = std::array<int,4>;  // number of types with 1, 2, 3, 4 tiles
struct HonorClass { HonorShape shape; Profile profile; Count weight; };

// A base-five index describes one suit (9 types) or the honors (7 types).
// Mark each legal target of specified meld/head counts, then transform each
// coordinate to obtain min_target sum_i max(0,target[i]-observed[i]).
std::vector<Distance> calculate_distances(int types, bool suited) {
    std::vector<int> powers(types+1, 1);
    for (int i=1; i<=types; ++i) powers[i] = 5*powers[i-1];
    std::vector<Distance> table(powers.back());
    for (auto& v : table) v.fill(15);
    table[0][0] = 0;
    std::vector<int> digits(types);
    for (int idx = 0; idx < powers.back(); ++idx) {
        int code = idx;
        for (int i = 0; i < types; ++i) { digits[i] = code % 5; code /= 5; }
        for (int head = 0; head <= 1; ++head) {
            for (int meld = 0; meld <= 4; ++meld) {
                int k = 5*head + meld;
                if (table[idx][k] != 0) continue;
                for (int i = 0; i < types; ++i) {
                    if (!head && digits[i] <= 2)
                        table[idx+2*powers[i]][k+5] = 0;
                    if (meld == 4) continue;
                    if (digits[i] <= 1)
                        table[idx+3*powers[i]][k+1] = 0;
                    if (suited && i+2 < types && digits[i] < 4 &&
                        digits[i+1] < 4 && digits[i+2] < 4) {
                        table[idx+powers[i]+powers[i+1]+powers[i+2]][k+1] = 0;
                    }
                }
            }
        }
    }
    for (int i = 0; i < types; ++i) {
        int s = powers[i];
        for (int base = 0; base < powers.back(); base += 5*s) {
            for (int r = 1; r <= 4; ++r) {
                for (int off = 0; off < s; ++off) {
                    auto& current = table[base+r*s+off];
                    const auto& smaller = table[base+(r-1)*s+off];
                    for (int k = 0; k < 10; ++k)
                        current[k] = std::min(current[k],smaller[k]);
                }
            }
            for (int r = 3; r >= 0; --r) {
                for (int off = 0; off < s; ++off) {
                    auto& current = table[base+r*s+off];
                    const auto& larger = table[base+(r+1)*s+off];
                    for (int k = 0; k < 10; ++k)
                        current[k] = std::min<int>(current[k],1+larger[k]);
                }
            }
        }
    }
    return table;
}
Bins suit_profiles() {
    auto table = calculate_distances(9,true);
    Bins bins;
    for (int idx = 0; idx < int(table.size()); ++idx) {
        Profile p;
        p.dist = table[idx];
        int n = 0, code = idx;
        Count weight = 1;
        for (int i = 0; i < 9; ++i) {
            int x = code%5;
            code /= 5;
            n += x;
            weight *= choose4[x];
            p.unique += (x>0);
            p.pairs += (x>=2);
            if (i == 0 || i == 8) {
                p.terminals += (x>0);
                p.terminal_pair |= (x>=2);
            }
        }
        if (n > hand) continue;
        p.unique = std::min<int>(7,p.unique);
        bins[n][p] += weight;
    }
    return bins;
}
std::array<std::vector<HonorClass>,hand+1> honor_profiles() {
    auto table = calculate_distances(7,false);
    std::array<std::vector<HonorClass>,hand+1> out;
    for (int four=0; four<=7; ++four)
    for (int three=0; three<=7-four; ++three)
    for (int two=0; two<=7-four-three; ++two)
    for (int one=0; one<=7-four-three-two; ++one) {
        HonorShape shape{one,two,three,four};
        int n = one+2*two+3*three+4*four;
        if (n > hand) continue;
        Profile p;
        int zeros = 7-one-two-three-four;
        int code = 0;
        Count weight = 5040;
        constexpr int factorial[]{1,1,2,6,24,120,720,5040};
        weight /= factorial[zeros];
        for (int i = 0; i < 4; ++i) weight /= factorial[shape[i]];
        for (int i = 0; i < 4; ++i) for (int j = 0; j < shape[i]; ++j) {
            code = 5*code + i+1;
            weight *= choose4[i+1];
        }
        p.dist = table[code];
        p.terminals = p.unique = 7-zeros;
        p.pairs = two+three+four;
        p.terminal_pair = (p.pairs>0);
        out[n].push_back({shape,p,weight});
    }
    return out;
}
Profile combine(const Profile& x, const Profile& y) {
    Profile z;
    for (int m = 0; m <= 4; ++m) {
        int no_head = 15, head = 15;
        for (int i=0; i<=m; ++i) {
            int j = m-i;
            no_head = std::min(no_head,x.dist[i]+y.dist[j]);
            head = std::min({head,x.dist[i+5]+y.dist[j],x.dist[i]+y.dist[j+5]});
        }
        z.dist[m] = no_head;
        z.dist[5+m] = head;
    }
    z.unique = std::min(7,x.unique+y.unique);
    z.pairs = std::min(7,x.pairs+y.pairs);
    z.terminals = x.terminals+y.terminals;
    z.terminal_pair = x.terminal_pair || y.terminal_pair;
    return z;
}
Bins convolve(const Bins& a, const Bins& b) {
    Bins out;
    for (int n=0; n<=hand; ++n) {
        for (int l=0; l<=n; ++l) {
            for (const auto& [x,wx] : a[l]) for (const auto& [y,wy] : b[n-l]) {
                out[n][combine(x,y)] += wx*wy;
            }
        }
        std::cerr << ' ' << out[n].size();
    }
    std::cerr << '\n';
    return out;
}
Count choose(int n,int k) {
    if (k<0 || k>n) return 0;
    k=std::min(k,n-k);
    // Divide before multiplying, keeping each intermediate inside uint64_t.
    Count value=1;
    for (int i=1; i<=k; ++i) {
        int factor=n-k+i;
        int g=std::gcd(factor,i);
        value=value/(i/g)*(factor/g);
    }
    return value;
}
std::array<int,3> family_shanten(const Profile& p) {
    return {int(p.dist[9])-1,
            6-int(p.pairs)+std::max(0,7-int(p.unique)),
            13-int(p.terminals)-int(p.terminal_pair)};
}
int best_shanten(const std::array<int,3>& family) {
    return *std::min_element(family.begin(),family.end());
}
void paired_comparison(const Bins& suits, const std::vector<HonorClass>& honors) {
    const auto find_shape = [&](HonorShape shape) -> const Profile& {
        for (const auto& h : honors) if (h.shape==shape) return h.profile;
        throw std::logic_error("missing honor shape");
    };
    const auto& singles = find_shape({5,0,0,0});
    const auto& triplet = find_shape({2,0,1,0});
    std::map<std::array<int,4>,Count> counts;
    Count total=0, reversed=0, reversed_orphans_only=0;
    for (const auto& [suit,w] : suits[8]) {
        auto a = family_shanten(combine(suit,singles));
        auto b = family_shanten(combine(suit,triplet));
        counts[{best_shanten(a),best_shanten(b),a[0],b[0]}] += w;
        if (best_shanten(a)<best_shanten(b)) {
            reversed += w;
            if (a[2]<std::min(a[0],a[1])) reversed_orphans_only += w;
        }
        total += w;
    }
    std::cerr << "Five singles closer: " << reversed
              << ", including a strict orphans minimum: " << reversed_orphans_only << '\n';
    if (total!=choose(108,8)) throw std::logic_error("paired total mismatch");
    std::cout << "five_singles,triplet_two_singles,normal_five_singles,normal_triplet_two_singles,ways\n";
    for (const auto& [k,w] : counts)
        std::cout<<k[0]<<','<<k[1]<<','<<k[2]<<','<<k[3]<<','<<w<<'\n';
}
}
int main(int argc, char** argv) {
    const std::string mode=argc==2 ? argv[1] : "distribution";
    if (argc>2 || (mode!="paired" && mode!="families" && mode!="distribution")) {
        std::cerr << "Usage: ./exact [distribution|paired|families]\n";
        return 1;
    }
    auto one = suit_profiles();
    auto honors = honor_profiles();
    std::cerr << "1 suit:";
    for (const auto& b : one) std::cerr << ' ' << b.size();
    std::cerr << "\n2 suits:";
    auto two = convolve(one,one);
    std::cerr << "3 suits:";
    auto three = convolve(two,one);
    if (mode=="paired") {
        paired_comparison(three,honors[5]);
        return 0;
    }
    if (mode=="families")
        std::cout << "honors,normal,seven_pairs,thirteen_orphans,ways\n";
    else
        std::cout << "honors,singleton_types,pair_types,triplet_types,quad_types,shanten,ways\n";
    Count overall = 0;
    for (int h=0; h<=hand; ++h) {
        Count row_sum = 0;
        std::map<std::array<int,3>,Count> family_counts;
        for (const auto& honor : honors[h]) {
            std::array<Count,14> distribution{};
            for (const auto& [suit,sw] : three[hand-h]) {
                auto p=combine(suit,honor.profile);
                auto family=family_shanten(p);
                if (mode=="families") family_counts[family] += sw*honor.weight;
                int result=best_shanten(family);
                if (result<0 || result>13) throw std::logic_error("shanten range");
                distribution.at(result) += sw*honor.weight;
            }
            for (int s=0; s<14; ++s) if (distribution[s]) {
                if (mode!="families") {
                    std::cout << h;
                    for (int v : honor.shape) std::cout << ',' << v;
                    std::cout << ',' << s << ',' << distribution[s] << '\n';
                }
                row_sum += distribution[s];
            }
        }
        for (const auto& [k,w] : family_counts)
            std::cout<<h<<','<<k[0]<<','<<k[1]<<','<<k[2]<<','<<w<<'\n';
        if (row_sum != choose(28,h)*choose(108,hand-h))
            throw std::logic_error("conditional hand count mismatch");
        overall += row_sum;
    }
    if (overall != choose(136,hand)) throw std::logic_error("hand count mismatch");
    std::cerr << "Verified total = " << overall << '\n';
}
