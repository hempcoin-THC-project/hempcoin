# Checking the old THC chain against the KMD chain

These tools read the old Komodo era THC coin database (LevelDB chainstate) without any outside libraries, and compare
it with the THC notarizations that Komodo's notary nodes wrote into the KMD chain. Results are in Appendix M of the
chain audit (hempcoin.org/audit.html).

1. Build the reader (needs a C++20 compiler; uses the LevelDB source in src/leveldb and snappy.h here):

       L=../../../src/leveldb
       cmake -S $L -B /tmp/ldb -DLEVELDB_BUILD_TESTS=OFF -DLEVELDB_BUILD_BENCHMARKS=OFF   # only to generate port_config.h
       sed 's/#define HAVE_SNAPPY 0/#define HAVE_SNAPPY 1/' /tmp/ldb/include/port/port_config.h > port_config.h
       g++ -std=c++20 -O2 -DLEVELDB_PLATFORM_POSIX -I. -I$L -I$L/include -include port_config.h dump_leveldb.cc \
         $(ls $L/db/*.cc $L/table/*.cc $L/util/*.cc | grep -vE "_test|test_|bench|testutil|env_windows|leveldbutil|/db/c\.cc$") \
         $L/helpers/memenv/memenv.cc -o dump_leveldb -lpthread

2. Dump a copy of the chainstate (never the live folder): ./dump_leveldb /path/to/chainstate dump.bin
3. Run the analysis: python3 coin_heights.py dump.bin, python3 after_last_notarization.py dump.bin,
   python3 block_rewards.py dump.bin, python3 supply_total.py dump.bin (total coins in a copy; compare the two published copies). The out_*.txt files are the results for the published coin database.
4. kmd_thc_notarizations.json lists the KMD transactions found. Open any of them on a KMD explorer and read the
   OP_RETURN output: THC block hash (32 bytes, reversed), THC height (4 bytes, little endian), then "THC".
