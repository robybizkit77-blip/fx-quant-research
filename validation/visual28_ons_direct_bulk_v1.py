"""ONS grouped current-edition CSV archives. Exact pinned CDID and title; no historical replacement."""
import copy,csv,io,json,re,calendar,time,urllib.request,urllib.error
from email.utils import parsedate_to_datetime
from datetime import timezone
from datetime import date,datetime
from decimal import Decimal
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from urllib.parse import urlparse,urljoin,parse_qs,urlencode
from validation.visual28_guarded_append_v1 import PAT,need,sha,snapshot,verify_shared_registry,SHARED_REGISTRY,digest
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period
FILES={"lms.csv":"https://www.ons.gov.uk/employmentandlabourmarket/peopleinwork/employmentandemployeetypes/datasets/labourmarketstatistics/current","mm23.csv":"https://www.ons.gov.uk/economy/inflationandpriceindices/datasets/consumerpriceindices/current","ukea.csv":"https://www.ons.gov.uk/economy/grossdomesticproductgdp/datasets/unitedkingdomeconomicaccounts/current","ppi.csv":"https://www.ons.gov.uk/economy/inflationandpriceindices/datasets/producerpriceindexstatisticalbulletindataset/current","mgdp.csv":"https://www.ons.gov.uk/economy/grossdomesticproductgdp/datasets/gdpmonthlyestimateuktimeseriesdataset/current","mret.csv":"https://www.ons.gov.uk/economy/nationalaccounts/balanceofpayments/datasets/tradeingoodsmretsallbopeu2013timeseriesspreadsheet/current","qna.csv":"https://www.ons.gov.uk/economy/grossdomesticproductgdp/datasets/quarterlynationalaccounts/current","drsi.csv":"https://www.ons.gov.uk/businessindustryandtrade/retailindustry/datasets/retailsales/current"}
EXCLUDE=[30,31,50,51,53,54,56,57,140]
PINS=[
    [29,"KAI9","Salari regolari · crescita annua (AWE)","% YoY","monthly","lms.csv","KAI9","AWE: Whole Economy Year on Year Three Month Average Growth (%): Seasonally Adjusted Regular Pay Excluding Arrears"],
    [39,"ONS_D7NN","CPI servizi YoY","% YoY","monthly","mm23.csv","D7NN","CPI ANNUAL RATE: Services 2015=100"],
    [40,"ONS_D7NM","CPI beni YoY","% YoY","monthly","mm23.csv","D7NM","CPI ANNUAL RATE: Goods 2015=100"],
    [41,"ONS_DGD8","Tasso di risparmio famiglie","%, SA","quarterly","ukea.csv","DGD8","Households (S.14): Households' saving ratio (per cent): Current price: £m: SA"],
    [42,"ONS_CRYA","Reddito disponibile reale pro capite YoY","% YoY reale, SA","quarterly","ukea.csv","CRYA","Households: Real disposable Income, per head: Quarter on Quarter-4 growth %: Chained volume measure £: Seasonally adjusted"],
    [49,"ONS_UK_GHIP_INDEX","PPI input · indice","2015=100","monthly","ppi.csv","GHIP","PPI INDEX INPUT - C Inputs into production of Manufactured products, excluding Climate Change Levy 2015=100"],
    [52,"ONS_UK_GB7S_INDEX","PPI output · indice","2015=100","monthly","ppi.csv","GB7S","PPI INDEX OUTPUT DOMESTIC - C Manufactured products, excluding Duty 2015=100"],
    [55,"ONS_UK_GD74_INDEX","Prezzi importazioni manifattura · indice","2015=100","monthly","ppi.csv","GD74","PPI INDEX IMPORT - ATC Total 2015=100"],
    [58,"ECY2","PIL mensile reale · indice GVA","Index CVM SA","monthly","mgdp.csv","ECY2","Gross Value Added - Monthly (Index 1dp) :CVM SA"],
    [59,"ECY3","Valore aggiunto agricoltura · indice","Index CVM SA","monthly","mgdp.csv","ECY3","Agriculture, Forestry and Fishing (Index 1dp) :CVM SA"],
    [60,"ECY5","Valore aggiunto estrazione · indice","Index CVM SA","monthly","mgdp.csv","ECY5","Mining and Quarrying (Index 1dp) :CVM SA"],
    [61,"ECY6","Produzione manifatturiera · indice","Index CVM SA","monthly","mgdp.csv","ECY6","Manufacturing (Index 1dp) :CVM SA"],
    [62,"ECY7","Energia e gas · indice","Index CVM SA","monthly","mgdp.csv","ECY7","Electricity, gas, steam and air conditioning supply(Index 1dp) :CVM SA"],
    [63,"ECY8","Acqua e rifiuti · indice","Index CVM SA","monthly","mgdp.csv","ECY8","Water supply; Sewerage,waste management & remediation activities (Index 1dp) :CVM SA"],
    [64,"ECY9","Produzione costruzioni mensile · indice","Index CVM SA","monthly","mgdp.csv","ECY9","Construction (Index 1dp) :CVM SA"],
    [65,"ECYC","Produzione servizi · indice","Index CVM SA","monthly","mgdp.csv","ECYC","Service Industries - Total (Index 1dp) :CVM SA"],
    [66,"ECYD","Valore aggiunto commercio · indice","Index CVM SA","monthly","mgdp.csv","ECYD","Wholesale & retail trade; Repair of motor vehicles/cycles (Index 1dp) :CVM SA"],
    [67,"ECYG","Valore aggiunto trasporti · indice","Index CVM SA","monthly","mgdp.csv","ECYG","Transportation and Storage (Index 1dp) :CVM SA"],
    [68,"ECYH","Valore aggiunto alloggi e ristorazione · indice","Index CVM SA","monthly","mgdp.csv","ECYH","Accommodation and food service activities (Index 1dp) :CVM SA"],
    [69,"ECYI","Valore aggiunto informazione · indice","Index CVM SA","monthly","mgdp.csv","ECYI","Information and communication (Index 1dp) :CVM SA"],
    [70,"ECYJ","Valore aggiunto finanza · indice","Index CVM SA","monthly","mgdp.csv","ECYJ","Financial and insurance activities (Index 1dp) :CVM SA"],
    [71,"ECYK","Valore aggiunto immobiliare · indice","Index CVM SA","monthly","mgdp.csv","ECYK","Real estate activities (Index 1dp) :CVM SA"],
    [72,"ECYL","Valore aggiunto professioni · indice","Index CVM SA","monthly","mgdp.csv","ECYL","Professional, scientific and technical activities (Index 1dp) :CVM SA"],
    [73,"ECYP","Valore aggiunto servizi amministrativi · indice","Index CVM SA","monthly","mgdp.csv","ECYP","Administrative and Support Service Activities (Index 1dp) :CVM SA"],
    [74,"ECYQ","Valore aggiunto amministrazione pubblica · indice","Index CVM SA","monthly","mgdp.csv","ECYQ","Public admin and defence; Compulsory social security (Index 1dp) :CVM SA"],
    [75,"ECYR","Valore aggiunto istruzione · indice","Index CVM SA","monthly","mgdp.csv","ECYR","Education (Index 1dp) :CVM SA"],
    [76,"ECYS","Valore aggiunto sanità · indice","Index CVM SA","monthly","mgdp.csv","ECYS","Human health and social work activities (Index 1dp) :CVM SA"],
    [77,"ECYT","Valore aggiunto arte e ricreazione · indice","Index CVM SA","monthly","mgdp.csv","ECYT","Arts, Entertainment and Recreation (Index 1dp) :CVM SA "],
    [78,"ECYU","Valore aggiunto altri servizi · indice","Index CVM SA","monthly","mgdp.csv","ECYU","Other service activities (Index 1dp) :CVM SA"],
    [79,"ECYX","PIL mensile reale MoM","% MoM SA","monthly","mgdp.csv","ECYX","Gross Value Added - Monthly (period on period growth) :CVM SA"],
    [80,"ED2R","PIL mensile reale YoY","% YoY SA","monthly","mgdp.csv","ED2R","Gross Value Added - Monthly (period on period 1 year ago growth ) :CVM SA"],
    [81,"ED3H","PIL mensile reale · 3M/3M","% 3M/3M SA","monthly","mgdp.csv","ED3H","Gross Value Added - Monthly (3 month on 3 month growth) :CVM SA"],
    [82,"ECYZ","Produzione industriale MoM","% MoM SA","monthly","mgdp.csv","ECYZ","Production Industries - Total (period on period growth) :CVM SA"],
    [83,"ED2T","Produzione industriale YoY","% YoY SA","monthly","mgdp.csv","ED2T","Production Industries - Total (period on period 1 year ago growth) :CVM SA"],
    [84,"ECZA","Manifattura MoM","% MoM SA","monthly","mgdp.csv","ECZA","Manufacturing (period on period growth) :CVM SA"],
    [85,"ECZE","Costruzioni mensili MoM","% MoM SA","monthly","mgdp.csv","ECZE","Construction (period on period growth) :CVM SA"],
    [86,"ECZG","Servizi mensili MoM","% MoM SA","monthly","mgdp.csv","ECZG","Service Industries - Total (period on period growth) :CVM SA"],
    [87,"ED2Z","Servizi mensili YoY","% YoY SA","monthly","mgdp.csv","ED2Z","Service Industries - Total (period on period 1 year ago growth) :CVM SA"],
    [88,"MGRZ","Occupati LFS · livello","Migliaia di persone SA","monthly","lms.csv","MGRZ","Number of People in Employment (aged 16 and over, seasonally adjusted):000s"],
    [89,"MGSC","Disoccupati LFS · livello","Migliaia di persone SA","monthly","lms.csv","MGSC","LFS: Unemployed: UK: All: Aged 16+: 000s: SA: Annual = 4 quarter average"],
    [90,"LF2M","Inattivi LFS 16–64 · livello","Migliaia di persone SA","monthly","lms.csv","LF2M","LFS: Economically Inactive: UK: All: Aged 16-64: Thousands: SA"],
    [91,"LF2S","Inattività LFS 16–64 · tasso","% SA","monthly","lms.csv","LF2S","LFS: Economic inactivity rate: UK: All: Aged 16-64: %: SA"],
    [92,"YBUS","Ore lavorate effettive settimanali","Milioni di ore SA","monthly","lms.csv","YBUS","LFS: Total actual weekly hours worked (millions): UK: All: SA"],
    [93,"YBUV","Ore settimanali medie effettive","Ore SA","monthly","lms.csv","YBUV","LFS: Avg actual weekly hours of work: UK: All workers in main & 2nd job: SA"],
    [94,"YCBE","Occupazione a tempo pieno LFS","Migliaia di persone SA","monthly","lms.csv","YCBE","LFS: In employment: Full-time: UK: All: Thousands: SA"],
    [95,"YCBH","Occupazione part-time LFS","Migliaia di persone SA","monthly","lms.csv","YCBH","LFS: In employment: Part-time: UK: All: Thousands: SA"],
    [96,"YCDA","Part-time involontario LFS","% SA","monthly","lms.csv","YCDA","LFS: Part-time workers: % could not find full-time job: UK: All: SA"],
    [97,"AP2Y","Posti vacanti · totale","Migliaia SA","monthly","lms.csv","AP2Y","UK Vacancies (thousands) - Total"],
    [98,"JP9I","Posti vacanti · manifattura","Migliaia SA","monthly","lms.csv","JP9I","UK Job Vacancies (thousands) - Manufacturing"],
    [99,"JP9Z","Posti vacanti · servizi","Migliaia SA","monthly","lms.csv","JP9Z","UK Job Vacancies (thousands) - Total Services"],
    [100,"A2FA","Salari reali regolari YoY","% YoY SA","monthly","lms.csv","A2FA","AWE: Whole Economy Real Terms Year on Year three Month Growth (%): Seasonally Adjusted Regular Pay"],
    [101,"A3WW","Salari reali totali YoY","% YoY SA","monthly","lms.csv","A3WW","AWE: Whole Economy Real Terms Year on Year Three Month Growth (%): Seasonally Adjusted Total Pay"],
    [102,"KAC3","Salari totali nominali YoY","% YoY SA","monthly","lms.csv","KAC3","AWE: Whole Economy Year on Year Three Month Average Growth (%): Seasonally Adjusted Total Pay Excluding Arrears"],
    [103,"KAJ4","Salari regolari privati YoY","% YoY SA","monthly","lms.csv","KAJ4","AWE: Private Sector Year on Year Three Month Average Growth (%): Seasonally Adjusted Regular Pay Excluding Arrears"],
    [104,"KAJ7","Salari regolari pubblici YoY","% YoY SA","monthly","lms.csv","KAJ7","AWE: Public Sector Year on Year Three Month Average Growth (%): Seasonally Adjusted Regular Pay Excluding Arrears"],
    [105,"IKBH","Esportazioni beni e servizi","Milioni GBP, CP SA","monthly","mret.csv","IKBH","Total Trade (TT): WW: Exports: BOP: CP: SA"],
    [106,"IKBI","Importazioni beni e servizi","Milioni GBP, CP SA","monthly","mret.csv","IKBI","Total Trade (TT): WW: Imports: BOP: CP: SA"],
    [107,"IKBJ","Bilancia commerciale beni e servizi","Milioni GBP, CP SA","monthly","mret.csv","IKBJ","Total Trade (TT): WW: Balance: BOP: CP: SA"],
    [108,"BOKG","Esportazioni beni","Milioni GBP, CP SA","monthly","mret.csv","BOKG","Trade in Goods (T): WW: Exports: BOP: CP: SA"],
    [109,"BOKH","Importazioni beni","Milioni GBP, CP SA","monthly","mret.csv","BOKH","Trade in Goods (T): WW: Imports: BOP: CP: SA"],
    [110,"BOKI","Saldo commerciale beni","Milioni GBP, CP SA","monthly","mret.csv","BOKI","Trade in Goods (T): WW: Balance: BOP: CP: SA"],
    [111,"IKBB","Esportazioni servizi","Milioni GBP, CP SA","monthly","mret.csv","IKBB","Trade in Services (TS): WW: Exports: BOP: CP: SA"],
    [112,"IKBC","Importazioni servizi","Milioni GBP, CP SA","monthly","mret.csv","IKBC","Trade in Services (TS): WW: Imports: BOP: CP: SA"],
    [113,"IKBD","Saldo commerciale servizi","Milioni GBP, CP SA","monthly","mret.csv","IKBD","Trade in Services (TS): WW: Balance: BOP: CP: SA"],
    [114,"CPLZ","Saldo commerciale esclusi beni irregolari","Milioni GBP, CP SA","monthly","mret.csv","CPLZ","Total Trade less erratics (TTlessE): WW: Balance: BOP: CP: SA"],
    [115,"BOPN","Esportazioni combustibili","Milioni GBP, CP SA","monthly","mret.csv","BOPN","Trade in Goods: Fuels (3): WW: Exports: BOP: CP: SA"],
    [116,"BQAT","Importazioni combustibili","Milioni GBP, CP SA","monthly","mret.csv","BQAT","Trade in Goods: Fuels (3): WW: Imports: BOP: CP: SA"],
    [117,"IKBK","Esportazioni reali beni e servizi","Milioni GBP, CVM SA","monthly","mret.csv","IKBK","Total Trade (TT): WW: Exports: BOP: CVM: SA"],
    [118,"IKBL","Importazioni reali beni e servizi","Milioni GBP, CVM SA","monthly","mret.csv","IKBL","Total Trade (TT): WW: Imports: BOP: CVM: SA"],
    [119,"IKBE","Esportazioni reali servizi","Milioni GBP, CVM SA","monthly","mret.csv","IKBE","Trade in Services (TS): WW: Exports: BOP: CVM: SA"],
    [120,"IKBF","Importazioni reali servizi","Milioni GBP, CVM SA","monthly","mret.csv","IKBF","Trade in Services (TS): WW: Imports: BOP: CVM: SA"],
    [121,"CTSL","Ragioni di scambio beni","Indice IDEF SA","monthly","mret.csv","CTSL","Trade in Goods: WW: Total: Terms of Trade: BOP: IDEF: SA"],
    [122,"IHYR","PIL reale YoY · conti nazionali","% YoY SA","quarterly","qna.csv","IHYR","Gross Domestic Product: q-on-q4 growth rate CVM SA %"],
    [123,"N3Y7","PIL reale pro capite QoQ","% QoQ SA","quarterly","qna.csv","N3Y7","GDP (Average) per head, q-on-q growth rate CVM SA %"],
    [124,"N3Y8","PIL reale pro capite YoY","% YoY SA","quarterly","qna.csv","N3Y8","GDP (Average) per head, q-on-q4 growth rate CVM SA %"],
    [125,"KGZ7","Consumi reali famiglie YoY","% YoY SA","quarterly","qna.csv","KGZ7","Households four quarter growth rate CVM SA %"],
    [126,"ABJR","Consumi reali famiglie · livello","Milioni GBP, CVM SA","quarterly","qna.csv","ABJR","Household final consumption expenditure :National concept CVM SA - £m"],
    [127,"KG7T","Investimenti fissi reali YoY","% YoY SA","quarterly","qna.csv","KG7T","Gross fixed capital formation - q-on-q4 growth rate CVM SA %"],
    [128,"KG7P","Investimenti reali imprese QoQ","% QoQ SA","quarterly","qna.csv","KG7P","Gross Fixed Capital Formation: Business Investment: CVM SA: £m, % change, latest quarter on previous quarer"],
    [129,"KG7S","Investimenti reali imprese YoY","% YoY SA","quarterly","qna.csv","KG7S","Gross Fixed Capital Formation: Business Investment: CVM SA: £m, % change, latest quarter on corresponding quarter of previous year"],
    [130,"NPEL","Investimenti reali imprese · livello","Milioni GBP, CVM SA","quarterly","qna.csv","NPEL","Gross Fixed Capital Formation: Business Investment: CVM SA: £m"],
    [131,"DFEG","Investimenti reali abitazioni · livello","Milioni GBP, CVM SA","quarterly","qna.csv","DFEG","Gross Fixed Capital Formation:Total Economy: Dwellings: D0-9:CVM SA £m"],
    [132,"DLWO","Investimenti reali macchinari","Milioni GBP, CVM SA","quarterly","qna.csv","DLWO","Gross Fixed Capital Formation: Plant & Machinery: CVM SA: £m"],
    [133,"DLWF","Investimenti reali pubblici","Milioni GBP, CVM SA","quarterly","qna.csv","DLWF","Gross Fixed Capital Formation:Total General Government P51:CVM SA: £m"],
    [134,"EQDO","Investimenti reali intangibili","Milioni GBP, CVM SA","quarterly","qna.csv","EQDO","Gross Fixed Capital Formation: Total Economy:All Intangible Fixed Assets CVM SA"],
    [135,"KHC4","Consumi reali beni durevoli QoQ","% QoQ SA","quarterly","qna.csv","KHC4","Household Final Consumption Expenditure: Durable goods: One quarter growth rate %: Chained Volume Measures: Seasonally Adjusted"],
    [136,"KHD8","Consumi reali beni QoQ","% QoQ SA","quarterly","qna.csv","KHD8","Household Final Consumption Expenditure: Total goods: One quarter growth rate %: Chained Volume Measures: Seasonally Adjusted"],
    [137,"KHG8","Consumi reali servizi QoQ","% QoQ SA","quarterly","qna.csv","KHG8","Household Final Consumption Expenditure: Services: One quarter growth rate %: Chained Volume Measures: Seasonally Adjusted"],
    [138,"IHYU","Deflatore PIL YoY","% YoY SA","quarterly","qna.csv","IHYU","GDP Deflator: Quarter on quarter previous year growth: SA %"],
    [139,"GHIO","PPI input core · indice","2015=100","monthly","ppi.csv","GHIO","PPI INDEX INPUT - C_X_FBTP Inputs into production of Core manufactured products, excluding Climate Change Levy 2015=100"],
    [141,"YBFP","Reddito nazionale disponibile reale · indice","Index CVM SA","quarterly","qna.csv","YBFP","Gross National Disposable Income index: CVM: Seasonally adjusted"],
    [142,"KGI5","Redditi da lavoro dipendente nominali YoY","% YoY SA","quarterly","qna.csv","KGI5","Compensation of employees four quarter growth rate %"],
    [143,"KH5B","Risultato lordo di gestione imprese non finanziarie private YoY","% YoY SA","quarterly","qna.csv","KH5B","Private non-financial corporations (S.11002+S.11003): Gross Operating Surplus: Resource: Q on Q-4 growth %: CP £m: SA"],
    [144,"ZZ5M","Contributo al PIL · consumi famiglie","pp QoQ SA","quarterly","qna.csv","ZZ5M","Household final consumption expenditure, cont Q on Q"],
    [145,"ZZ5N","Contributo al PIL · consumi NPISH","pp QoQ SA","quarterly","qna.csv","ZZ5N","NPISH final consumption expenditure, cont Q on Q"],
    [146,"ZZ5O","Contributo al PIL · consumi pubblici","pp QoQ SA","quarterly","qna.csv","ZZ5O","General Government final consumption expenditure, cont Q on Q"],
    [147,"ZZ5P","Contributo al PIL · formazione lorda di capitale","pp QoQ SA","quarterly","qna.csv","ZZ5P","Gross Capital Formation, cont Q on Q"],
    [148,"ZZ5Q","Contributo al PIL · investimenti fissi","pp QoQ SA","quarterly","qna.csv","ZZ5Q","Gross fixed capital formation, cont Q on Q"],
    [149,"ZZ5R","Contributo al PIL · investimenti imprese","pp QoQ SA","quarterly","qna.csv","ZZ5R","Business investment, cont Q on Q"],
    [150,"ZZ5U","Contributo al PIL · commercio netto","pp QoQ SA","quarterly","qna.csv","ZZ5U","Net trade, cont Q on Q"],
    [151,"CAFU","Variazione scorte reali · livello","Milioni GBP, CVM SA","quarterly","qna.csv","CAFU","Changes in inventories including alignment adjustment - CVM NAYear SA £m"],
    [152,"ZZ8U","Deflatore consumi famiglie YoY","% YoY SA","quarterly","qna.csv","ZZ8U","Deflator: Household final consumption expenditure, growth Q on Q yr ago"],
    [153,"KGA3","Consumi reali alimentari e bevande QoQ","% QoQ SA","quarterly","qna.csv","KGA3","Household Final Consumption Expenditure: Food & drink: One quarter growth rate %: Chained Volume Measures: Seasonally Adjusted"],
    [154,"KGD5","Consumi reali ristoranti e hotel QoQ","% QoQ SA","quarterly","qna.csv","KGD5","Household Final Consumption Expenditure: Restaurants & hotels: One quarter growth rate %: Chained Volume Measures: Seasonally Adju"],
    [155,"KGG5","Consumi reali abbigliamento e calzature QoQ","% QoQ SA","quarterly","qna.csv","KGG5","Household Final Consumption Expenditure: Clothing & footwear: One quarter growth rate %: Chained Volume Measures: Seasonally Adjus"],
    [156,"KGH3","Consumi reali abitazione QoQ","% QoQ SA","quarterly","qna.csv","KGH3","Household Final Consumption Expenditure: Housing: One quarter growth rate %: Chained Volume Measures: Seasonally Adjusted"],
    [157,"KGJ8","Consumi reali trasporti QoQ","% QoQ SA","quarterly","qna.csv","KGJ8","Household Final Consumption Expenditure: Transport: One quarter growth rate %: Chained Volume Measures: Seasonally Adjusted"],
    [158,"KGL4","Consumi reali ricreazione e cultura QoQ","% QoQ SA","quarterly","qna.csv","KGL4","Household Final Consumption Expenditure: Recreation & culture: One quarter growth rate %: Chained Volume Measures: Seasonally Adju"],
    [159,"KHC5","Consumi reali beni durevoli YoY","% YoY SA","quarterly","qna.csv","KHC5","Household Final Consumption Expenditure: Durable goods: Four quarter growth rate %: Chained Volume Measures: Seasonally Adjusted"],
    [160,"KHD9","Consumi reali beni YoY","% YoY SA","quarterly","qna.csv","KHD9","Household Final Consumption Expenditure: Total goods: Four quarter growth rate %: Chained Volume Measures: Seasonally Adjusted"],
    [161,"KHG9","Consumi reali servizi YoY","% YoY SA","quarterly","qna.csv","KHG9","Household Final Consumption Expenditure: Services: Four quarter growth rate %: Chained Volume Measures: Seasonally Adjusted"],
    [162,"L655","Investimenti reali abitazioni private QoQ","% QoQ SA","quarterly","qna.csv","L655","GFCF private sector dwellings one quarter growth rate CVM SA %"],
    [163,"L656","Investimenti reali abitazioni private YoY","% YoY SA","quarterly","qna.csv","L656","GFCF private sector dwellings four quarter growth rate CVM SA %"],
    [164,"L636","Investimenti reali abitazioni private · livello","Milioni GBP, CVM SA","quarterly","qna.csv","L636","GFCF:Private sector: TOTAL: Dwellings, excluding land: £m: CVM: SA"],
    [165,"CRXX","Reddito disponibile reale pro capite · livello","GBP CVM SA","quarterly","ukea.csv","CRXX","Households: Real disposable Income, per head: Chained volume measure (reference year = 2024) £: Seasonally adjusted"],
    [166,"CRXZ","Reddito disponibile reale pro capite QoQ","% SA","quarterly","ukea.csv","CRXZ","Households: Real disposable Income, per head: Quarter on Quarter-1 growth %: Chained volume measure £: Seasonally adjusted"],
    [167,"CRXV","Reddito disponibile nominale pro capite YoY","% SA","quarterly","ukea.csv","CRXV","Households: Gross disposable income per head: Quarter on Quarter-4 growth %: Current price £: Seasonally adjusted"],
    [168,"CSF2","Reddito disponibile reale famiglie QoQ","% SA","quarterly","ukea.csv","CSF2","Households (S.14): Real Household disposable income (RHDI): CVM: £m: SA: Q on Q-1 growth rate % (reference year 2024)"],
    [169,"CSGH","Reddito disponibile reale famiglie YoY","% SA","quarterly","ukea.csv","CSGH","Households (S.14): Real Household disposable income (RHDI): CVM: £m: SA: Q on Q-4 growth rate % (reference year 2024)"],
    [170,"CT8P","Accreditamento netto famiglie · quota PIL","% SA","quarterly","ukea.csv","CT8P","Households (S.14): Net lending/borrowing from the non-financial account as a percentage of GDP: SA"],
    [171,"CT8J","Accreditamento netto imprese private non finanziarie · quota PIL","% SA","quarterly","ukea.csv","CT8J","Private non-financial corporations (S1102+S11003): Net lending/borrowing from the non-financial account as a percentage of GDP: SA"],
    [172,"HBOP","Partite correnti · saldo","Milioni GBP SA","quarterly","ukea.csv","HBOP","BoP Current Account Balance SA £m"],
    [173,"AA6H","Partite correnti · quota PIL","% PIL","quarterly","ukea.csv","AA6H","BoP: current account balance as per cent of GDP"],
    [174,"HBOJ","Saldo redditi primari","Milioni GBP SA","quarterly","ukea.csv","HBOJ","BoP Primary Income Balance SA £m"],
    [175,"IKBP","Saldo redditi secondari","Milioni GBP SA","quarterly","ukea.csv","IKBP","Secondary Income (BPM6) total bal. CP SA: £m"],
    [176,"HBOM","Saldo redditi da investimenti","Milioni GBP SA","quarterly","ukea.csv","HBOM","BoP Investment Income Balance SA £m"],
    [177,"FNVQ","Conto capitale · saldo","Milioni GBP SA","quarterly","ukea.csv","FNVQ","BOP: Capital Account Balance CP SA: £m"],
    [178,"D7G8","CPI alimentari e bevande analcoliche YoY","% YoY","monthly","mm23.csv","D7G8","CPI ANNUAL RATE 01 : FOOD AND NON-ALCOHOLIC BEVERAGES 2015=100"],
    [179,"D7G9","CPI alcol e tabacco YoY","% YoY","monthly","mm23.csv","D7G9","CPI ANNUAL RATE 02 : ALCOHOLIC BEVERAGES,TOBACCO 2015=100"],
    [180,"D7GA","CPI abbigliamento e calzature YoY","% YoY","monthly","mm23.csv","D7GA","CPI ANNUAL RATE 03 : CLOTHING AND FOOTWEAR 2015=100"],
    [181,"D7GB","CPI abitazione, acqua e combustibili YoY","% YoY","monthly","mm23.csv","D7GB","CPI ANNUAL RATE 04 : HOUSING, WATER AND FUELS 2015=100"],
    [182,"D7GC","CPI arredamento e manutenzione abitazione YoY","% YoY","monthly","mm23.csv","D7GC","CPI ANNUAL RATE 05 : FURN, HH EQUIP & REPAIR OF THE HOUSE 2015=100"],
    [183,"D7GD","CPI sanità YoY","% YoY","monthly","mm23.csv","D7GD","CPI ANNUAL RATE 06 : HEALTH 2015=100"],
    [184,"D7GE","CPI trasporti YoY","% YoY","monthly","mm23.csv","D7GE","CPI ANNUAL RATE 07 : TRANSPORT 2015=100"],
    [185,"D7GF","CPI comunicazioni YoY","% YoY","monthly","mm23.csv","D7GF","CPI ANNUAL RATE 08 : COMMUNICATION 2015=100"],
    [186,"D7GG","CPI ricreazione e cultura YoY","% YoY","monthly","mm23.csv","D7GG","CPI ANNUAL RATE 09 : RECREATION & CULTURE 2015=100"],
    [187,"D7GH","CPI istruzione YoY","% YoY","monthly","mm23.csv","D7GH","CPI ANNUAL RATE 10 : EDUCATION 2015=100"],
    [188,"D7GI","CPI ristoranti e hotel YoY","% YoY","monthly","mm23.csv","D7GI","CPI ANNUAL RATE 11 : HOTELS, CAFES AND RESTAURANTS 2015=100"],
    [189,"D7GJ","CPI altri beni e servizi YoY","% YoY","monthly","mm23.csv","D7GJ","CPI ANNUAL RATE 12 : MISCELLANEOUS GOODS AND SERVICES 2015=100"],
    [190,"DKK3","CPI beni industriali non energetici YoY","% YoY","monthly","mm23.csv","DKK3","CPI 12mth: Non-energy industrial goods (G) 2015=100"],
    [191,"DKL5","CPI energia YoY","% YoY","monthly","mm23.csv","DKL5","CPI 12mth: Energy (G) 2015=100"],
    [192,"DKL6","CPI elettricità e gas YoY","% YoY","monthly","mm23.csv","DKL6","CPI 12mth: Electricity, gas & misc. energy (G) 2015=100"],
    [193,"DKL2","CPI alimentari non lavorati YoY","% YoY","monthly","mm23.csv","DKL2","CPI 12mth: Unprocessed food (G) 2015=100"],
    [194,"DKK9","CPI alimentari lavorati e bevande analcoliche YoY","% YoY","monthly","mm23.csv","DKK9","CPI 12mth: Processed food & non-alcoholic beverages (G) 2015=100"],
    [195,"L55O","CPIH headline YoY","% YoY","monthly","mm23.csv","L55O","CPIH ANNUAL RATE 00: ALL ITEMS 2015=100"],
    [196,"L5P7","CPIH costi abitazione proprietari YoY","% YoY","monthly","mm23.csv","L5P7","CPIH ANNUAL RATE 04.2: OWNER OCCUPIERS' HOUSING COSTS 2015=100"],
    [197,"D7OE","CPI headline MoM","% MoM","monthly","mm23.csv","D7OE","CPI MONTHLY RATE 00: ALL ITEMS 2015=100"],
    [198,"DKI7","CPI core MoM","% MoM","monthly","mm23.csv","DKI7","CPI 1mth: Excluding energy, food, alcohol & tobacco (SP) 2015=100"],
    [199,"J467","Vendite al dettaglio escl. carburanti · volume","Index volume SA","monthly","drsi.csv","J467","RSI:Volume Seasonally Adjusted:All Retailers ex fuel:All Business Index"],
    [200,"EAPT","Vendite alimentari · volume","Index volume SA","monthly","drsi.csv","EAPT","RSI:Predominantly food stores (vol sa):All Business Index"],
    [201,"EAPV","Vendite non alimentari · volume","Index volume SA","monthly","drsi.csv","EAPV","RSI:Predominantly non-food stores (vol sa):All Business Index"],
    [202,"EAPU","Vendite negozi non specializzati · volume","Index volume SA","monthly","drsi.csv","EAPU","RSI:Non-specialised stores (vol sa):All Business Index"],
    [203,"EAPW","Vendite altri beni non alimentari · volume","Index volume SA","monthly","drsi.csv","EAPW","RSI:Other non-food stores (vol sa):All Business Index"],
    [204,"EAPX","Vendite tessili e abbigliamento · volume","Index volume SA","monthly","drsi.csv","EAPX","RSI:textiles:clothing:footwear (vol sa):All Business Index"],
    [205,"EAPY","Vendite beni per la casa · volume","Index volume SA","monthly","drsi.csv","EAPY","RSI:Household goods stores (vol sa):All Business Index"],
    [206,"J5DZ","Vendite fuori negozio · volume","Index volume SA","monthly","drsi.csv","J5DZ","RSI:Volume Seasonally Adjusted:Non-store Retailing:All Business Index"],
    [207,"JO5A","Vendite carburanti · volume","Index volume SA","monthly","drsi.csv","JO5A","RSI:Volume Seasonally Adjusted:Automotive fuel:All Business Index"]
]
class Links(HTMLParser):
    def __init__(self):super().__init__(convert_charrefs=True);self.urls=[]
    def handle_starttag(self,tag,attrs):
        if tag=="a":
            href=dict(attrs).get("href","")
            if href:self.urls.append(href)
ROLLING_END_MONTH={88,89,90,91,92,93,94,95,96,97,98,99}
def end_month(d):
    y,m=map(int,d.split("-"));return f"{y+(m==12):04d}-{m%12+1:02d}"
def archive_period(s,f):
    s=s.strip()
    if f=="M":
        for fmt in ("%Y %b","%Y %B","%Y-%m"):
            try:return datetime.strptime(s.title(),fmt).strftime("%Y-%m")
            except ValueError:pass
    if f=="Q":
        m=re.fullmatch(r"(\d{4})[ -]Q([1-4])",s,re.I)
        if m:return f"{m[1]}-Q{m[2]}"
    return None
def download_archive(url):
    # Larger published CPI archives can exceed the old generic 20 MB ceiling.
    # Bounded reads, exact HTTPS host, explicit error diagnosis and respectful retry.
    limit=80_000_000
    for attempt in range(2):
        try:
            req=urllib.request.Request(url,headers={"User-Agent":"FX Quant Research validation/1.0","Accept":"text/csv,application/octet-stream;q=0.9,*/*;q=0.1"})
            with urllib.request.urlopen(req,timeout=40) as response:
                target=urlparse(response.url)
                need(response.status==200 and target.scheme=="https" and target.hostname=="www.ons.gov.uk" and not target.username and not target.password,"ONS archive final host")
                raw=response.read(limit+1)
                need(len(raw)<=limit,"ONS archive exceeds 80 MB bound")
                need(bool(raw),"ONS empty archive")
            return raw,sha(raw)
        except urllib.error.HTTPError as ex:
            if attempt or ex.code not in (429,500,502,503,504):raise
            retry=ex.headers.get("Retry-After")
            delay=12.0
            if retry:
                try:delay=max(0,float(retry))
                except ValueError:delay=max(0,(parsedate_to_datetime(retry)-datetime.now(timezone.utc)).total_seconds())
            # Never shorten a publisher's requested wait. Defer the batch if outside budget.
            if delay>30:raise
            time.sleep(max(2,delay))
def fetch(task):
    name,url,codes=task
    try:
        # The exact /file?uri=current/name route was verified in run 48096789686.
        # Avoid a redundant dataset-page request for each workbook; validate CSV identity and release date below.
        src="https://www.ons.gov.uk/file?"+urlencode({"uri":urlparse(url).path.rstrip("/")+"/"+name})
        raw,h=download_archive(src);ph=None
        table=list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
        need(table and table[0][0].strip().lower()=="title","ONS title row")
        headers=[r for r in table if r and r[0].strip().lower()=="cdid"]
        need(len(headers)==1,"ONS CDID row")
        header=headers[0];titles=table[0];out={}
        release=[r[1] for r in table if len(r)>1 and r[0].strip().lower()=="release date"]
        need(len(release)==1,"ONS release metadata")
        rd=None
        for fmt in ("%d-%m-%Y","%d/%m/%Y","%d %B %Y","%d %b %Y"):
            try:rd=datetime.strptime(release[0].strip(),fmt).date();break
            except ValueError:pass
        need(rd is not None,"ONS release date format "+str(release[0]))
        for code,f in codes:
            hits=[i for i,x in enumerate(header) if x.strip()==code]
            if len(hits)!=1:continue
            i=hits[0];values={}
            for r in table:
                if not r or len(r)<=i:continue
                d=archive_period(r[0],f)
                if d is None:continue
                v=r[i].strip()
                if v in ("","..",":","-","[x]","[z]","[c]","[u]"):continue
                try:q=Decimal(v.replace(",",""))
                except Exception:raise ValueError("ONS invalid numeric cell "+code)
                need(q.is_finite() and d not in values,"ONS duplicate observation")
                values[d]=q
            out[(code,f)]=(titles[i],values)
        return name,(src,h,ph,rd,out),None
    except Exception as e:return name,None,str(e)[:250]
def extend(raw,candidate,cutoff):
    data=snapshot(candidate);original=copy.deepcopy(data);groups=defaultdict(list);reports=[]
    for i,sid,label,unit,freq,name,code,title in PINS:
        s=data["macro"]["GBP"][i];p=s["current_vintage_provenance"];r=s["external_sync_route"]
        rec={"currency":"GBP","site_index":i,"label":label,"cdid":code,"archive":name,"added":0}
        try:
            need(not s.get("engine_series_id") and (s["source_series_id"],s["label"],s["unit"],s["frequency"])==(sid,label,unit,freq),"ONS pinned site identity")
            need(s["source_url"]==r["source_url"]==FILES[name] and r["status"]=="official_archive_import_manual_sync_not_certified","ONS archive route")
            need(p["status"]=="OFFICIAL_ARCHIVE_CURRENT_REVISED_NOT_PIT" and p["archive"]==name and p["cdid"]==code and p["source_title"]==title and digest(p["sha256"]),"ONS archive provenance")
            f={"monthly":"M","quarterly":"Q"}[freq];a=history(s,f)
            groups[name].append((i,s,code,f,title,a,rec))
        except Exception as e:reports.append(dict(rec,status="BLOCKED_IDENTITY",reason=str(e)[:200]))
    tasks=[(name,FILES[name],[(x[2],x[3]) for x in entries]) for name,entries in groups.items()]
    results={}
    for task in tasks:
        name,r,e=fetch(task);results[name]=(r,e)
        if e and "429" in e:
            # Do not keep sending requests after the publisher rejects a bounded retry.
            for rest in tasks:
                if rest[0] not in results:results[rest[0]]=(None,"ONS deferred after publisher rate limit")
            break
        time.sleep(2)
    registry=json.loads(SHARED_REGISTRY.search(raw).group(1))
    for name,entries in groups.items():
        result,error=results[name]
        for i,s,code,f,title,a,rec in entries:
            try:
                need(result is not None,error or "ONS unavailable")
                src,h,ph,rd,official=result
                need(rd<=cutoff and (code,f) in official,"ONS release or CDID")
                actual,values=official[(code,f)]
                need(" ".join(actual.split())==" ".join(title.split()),"ONS publisher title changed")
                if i in ROLLING_END_MONTH:
                    need(name=="lms.csv" and f=="M" and "etichetta spostata dal mese centrale al finale" in s["history_note"],"ONS rolling-month contract")
                    shifted={end_month(d):v for d,v in values.items()}
                    need(len(shifted)==len(values),"ONS rolling-month uniqueness")
                    values=shifted;rec["reference_period_conversion"]="CENTER_MONTH_TO_END_MONTH_PLUS_ONE"
                lo,hi=min(a),max(a);b={d:v for d,v in values.items() if lo<=d<=hi};common=set(a)&set(b)
                diff=sum(a[d]!=b[d] for d in common)
                tail=sorted((d,v) for d,v in values.items() if d>hi and ending(d,f)<=cutoff)
                rec.update(source_url=src,source_sha256=h,release_page_sha256=ph,archive_route="PINNED_OFFICIAL_CURRENT_FILE",release_date=rd.isoformat(),overlap=len(common),different=diff,missing_site=len(b.keys()-a.keys()),missing_official=len(a.keys()-b.keys()),prospective_new=len(tail),last_date=s["last_date"],first_release_PIT_certified=False)
                if len(common)<20 or a!=b:reports.append(dict(rec,status="HISTORY_REVIEW",reason="full exact overlap not confirmed"));continue
                if not tail:reports.append(dict(rec,status="DIRECT_CONTRACT_MATCH_NO_TAIL"));continue
                links=[x for x in registry if x["c"]=="GBP" and x["label"]==s["label"] and all(s.get(k)==v for k,v in x["macro_identity"].items())]
                need(not links,"linked row requires explicit dependency contract")
                out=copy.deepcopy(s)
                out["dates"] += [format_period(d,f,s["last_date"]) for d,v in tail]
                out["values"] += [float(v) for d,v in tail]
                out.update(last_date=out["dates"][-1],last_value=out["values"][-1],observation_count=len(out["dates"]))
                need(history(out,f)==a|dict(tail),"ONS numeric roundtrip")
                rec.update(status="DIRECT_APPEND_TESTED",added=len(tail),last_date=out["last_date"])
                out["staging_update_receipt"]=copy.deepcopy(rec);data["macro"]["GBP"][i]=out;reports.append(rec)
            except Exception as e:reports.append(dict(rec,status="BLOCKED_SOURCE_REVIEW",reason=str(e)[:250],added=0))
    count=lambda d:sum(len(s["dates"]) for v in d["macro"].values() for s in v)
    need(len(PINS)==len(reports)==157 and count(data)-count(original)==sum(r["added"] for r in reports),"ONS conservation")
    need(verify_shared_registry(raw,data)==46,"ONS registry")
    if data==original:return candidate,reports
    m=PAT.search(candidate)
    payload=json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<","\\u003c").encode()
    out=candidate[:m.start(1)]+payload+candidate[m.end(1):]
    need(PAT.sub(b"",out)==PAT.sub(b"",raw) and snapshot(out)==data,"ONS HTML integrity")
    return out,reports
